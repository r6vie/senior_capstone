"""What eval runs spend, and the cheap client for the simulated member.

The real ledger is the client's AI_USAGE_LOG. This only breaks a run down so a report can say what
each step cost. Prices are dollars per million tokens (input, output, cache read); a cache write
costs 1.25 times input.
"""

import asyncio
import copy

import anthropic

from trove.ai.client import Claude

PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
# The member is only played, so a cheaper model does it; the product's own prompts run on the product model. Haiku was
# tried first: it opened nearly every answer with "Honestly" and never used Skip, which stopped testing either.
MEMBER_MODEL = "claude-sonnet-5-5"


# What the product ships on (docs/trove.md §4). A local .env may point the app at something cheaper, and an
# eval on that would measure the wrong model.
PRODUCT_MODEL = "claude-sonnet-5-5"


def on_model(claude: Claude, model: str) -> Claude:
    """The same client, including whatever guards it, on another model."""
    moved = copy.copy(claude)
    moved.model = model
    return moved


def member_client(claude: Claude) -> Claude:
    return on_model(claude, MEMBER_MODEL)


def product_client(claude: Claude) -> Claude:
    return on_model(claude, PRODUCT_MODEL)


class CountingClaude(Claude):
    """Passes calls through and adds up tokens, so each case reports what it cost."""

    def __init__(self, inner: Claude):
        self.model = inner.model
        self.inner = inner
        self.input_tokens = self.output_tokens = self.cached_tokens = self.written_tokens = self.calls = 0

    async def create(self, **params):
        response = await self.inner.create(**params)
        usage = response.usage
        self.calls += 1
        self.input_tokens += usage.input_tokens
        self.written_tokens += usage.cache_creation_input_tokens or 0
        self.cached_tokens += usage.cache_read_input_tokens or 0
        self.output_tokens += usage.output_tokens
        return response

    async def stream(self, **params):
        """Passed through, counted as a call. Its tokens are in the usage ledger, not here."""
        self.calls += 1
        async for text in self.inner.stream(**params):
            yield text

    def dollars(self) -> float:
        price_in, price_out, price_cached = PRICES[self.model]
        return (
            self.input_tokens * price_in
            + self.written_tokens * price_in * 1.25
            + self.cached_tokens * price_cached
            + self.output_tokens * price_out
        ) / 1_000_000

    def line(self) -> str:
        return (
            f"{self.model}: {self.calls} calls, {self.input_tokens + self.written_tokens:,} input + "
            f"{self.cached_tokens:,} cached, {self.output_tokens:,} output, ${self.dollars():.3f}"
        )


class Gated(Claude):
    """Passes calls through a few at a time, and waits out a rate limit instead of failing: runs share the
    organization's limit on concurrent requests with everyone else's sessions."""

    def __init__(self, inner: Claude, at_once: int = 4, tries: int = 6):
        self.model = inner.model
        self.inner = inner
        self.gate = asyncio.Semaphore(at_once)
        self.tries = tries

    async def create(self, **params):
        if self.inner.model != self.model:
            # Moved to another model by on_model; the gate (shared by every copy) stays the same.
            self.inner = on_model(self.inner, self.model)
        for attempt in range(self.tries):
            async with self.gate:
                try:
                    return await self.inner.create(**params)
                except anthropic.RateLimitError:
                    if attempt == self.tries - 1:
                        raise
            await asyncio.sleep(2 * 2**attempt)
        raise AssertionError("unreachable")
