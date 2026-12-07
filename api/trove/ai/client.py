"""A thin wrapper around the Anthropic SDK so every Claude call shares the same defaults."""

from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic
from anthropic.types.beta import BetaMessage
from fastapi import HTTPException, Request

from trove.ai import usage
from trove.ai.prompts import prompt_name
from trove.ai.scripted import ScriptedClaude, scripted_refusal
from trove.core.config import get_settings

# On a safety decline, the API re-runs the request on Anthropic's recommended fallback model.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that accept fallbacks="default". Haiku 5.5 has no server-side fallback and must not get it.
FALLBACK_MODELS = {"claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


class ClaudeRefused(Exception):
    """Claude (and its fallback) declined the request. Features decide what the member sees."""


class Claude:
    def __init__(self, api_key: str, model: str):
        self.model = model
        self.client = AsyncAnthropic(api_key=api_key)

    def request(self, params: dict) -> dict:
        """The full request body: Trove's defaults plus the caller's parameters."""
        extra = {"betas": [FALLBACK_BETA], "fallbacks": "default"} if self.model in FALLBACK_MODELS else {}
        return {"model": self.model, **params, **extra}

    async def create(self, **params) -> BetaMessage:
        """Send one Messages API request. Raises ClaudeRefused instead of returning a refusal, and
        usage.BudgetExceeded instead of spending past the budget."""
        usage.check_budget()
        response = await self.client.beta.messages.create(**self.request(params))
        # Before the refusal check: a declined request can still cost money.
        usage.record(response, prompt_name(params.get("system")))
        if response.stop_reason == "refusal":
            raise ClaudeRefused()
        return response

    async def stream(self, **params) -> AsyncIterator[str]:
        """The same request as create, streamed: yields text as it arrives, so a caller can act on the start
        of an answer before the end. Usage is recorded once the stream ends, and a refusal raises then."""
        usage.check_budget()
        async with self.client.beta.messages.stream(**self.request(params)) as stream:
            async for text in stream.text_stream:
                yield text
            response = await stream.get_final_message()
        usage.record(response, prompt_name(params.get("system")))
        if response.stop_reason == "refusal":
            raise ClaudeRefused()


def text_of(response: BetaMessage) -> str:
    """All text blocks of a response, joined. Thinking and tool blocks are skipped."""
    return "".join(block.text for block in response.content if block.type == "text").strip()


_claude: Claude | None = None


def ai_not_set_up() -> HTTPException:
    return HTTPException(
        status_code=503, detail="AI isn't set up. Add ANTHROPIC_API_KEY to .env and restart."
    )


def describe_ai(settings) -> str:
    """One line for the API's startup log, so a developer sees at once which AI the interview will use."""
    if settings.ai_mode == "scripted":
        return "AI: scripted (canned replies, no key, no cost)."
    if not settings.anthropic_api_key:
        return (
            "AI: not set up. ANTHROPIC_API_KEY is empty, so starting or answering the interview returns 503. "
            "Add a key to .env, or run python3 scripts/dev.py, which uses the scripted AI without one."
        )
    return f"AI: real ({settings.anthropic_model})."


def get_claude() -> Claude | ScriptedClaude:
    """FastAPI dependency: the shared Claude client, or 503 until ANTHROPIC_API_KEY is set.
    With AI_MODE=scripted, a stand-in that needs no key and spends nothing."""
    global _claude
    settings = get_settings()
    if settings.ai_mode == "scripted":
        # The app refuses to start like this, so this only guards settings changed while it runs. As a
        # 503 it stops the AI call and nothing else: routes that work without AI keep working.
        if refusal := scripted_refusal(settings):
            raise HTTPException(status_code=503, detail=refusal)
        return ScriptedClaude(settings.ai_scripted_delay_seconds)
    if not settings.anthropic_api_key:
        raise ai_not_set_up()
    if _claude is None or _claude.model != settings.anthropic_model:
        _claude = Claude(settings.anthropic_api_key, settings.anthropic_model)
    return _claude


def optional_claude(request: Request) -> Claude | ScriptedClaude | None:
    """For a route that works without AI and only sometimes uses it. A test's override of get_claude
    still applies here, so a test can never reach the real client through this."""
    provider = request.app.dependency_overrides.get(get_claude, get_claude)
    try:
        return provider()
    except HTTPException:
        return None
