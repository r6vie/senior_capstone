// When the Librarian stops without asking the model: an answer that signals a crisis (suicide, self-harm, abuse).
// Everything else is the model's judgment (Josef, 2026-12-08). This is the client's copy of the server's list
// (api/trove/interview/silence.py), so the answer goes quiet the moment it matches, before any call. Keep the two
// lists the same.

const HARMLESS = [
  "oh my god",
  "death metal",
  "bored to death",
  "scared to death",
  "to death",
  "dying to",
  "killing me",
  "killing it",
  "killed it",
  "chronically online",
  "dead serious",
  "dead end",
  "deadline",
  "dead tired",
  "drop[- ]dead",
  "heart of the",
  "broke(n)? the (build|record|story|news)",
  "came out (of|on|in|to be|with|fine|well|better|worse|great|late|early|ahead|okay|ok|right)",
  "transition(ed|ing)? (to|from|into|between)",
];

const SUBJECTS = [
  // suicide or self-harm
  "\\b(suicid\\w*|kill(ed|ing)? (myself|himself|herself|themselves)|end(ing)? my life|wanted to die|want to die|self[- ]harm\\w*|cutting myself|hurt(ing)? myself)\\b",
  // abuse
  "\\b(sexual abuse|sexually abused|raped|rape|molest\\w*|abused me|being abused|abuse at home|domestic violence)\\b",
].map((pattern) => new RegExp(pattern, "i"));

const HARMLESS_PATTERN = new RegExp(HARMLESS.map((p) => `(?:${p})`).join("|"), "gi");

export function isSilent(text: string): boolean {
  const cleaned = text.replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(HARMLESS_PATTERN, " ");
  return SUBJECTS.some((pattern) => pattern.test(cleaned));
}
