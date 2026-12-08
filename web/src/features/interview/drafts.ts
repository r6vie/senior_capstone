// Interview drafts in this browser's storage (AnswerPanel.tsx keeps them). Their key and the sign-out cleanup live
// here, apart from the answer panel, so signing out doesn't bring the interview's code into every page's first
// download.

export const DRAFT_PREFIX = "trove_interview_draft:";

/** Remove every saved draft on this browser. For sign-out, on a computer members may share. */
export function clearAllDrafts() {
  try {
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith(DRAFT_PREFIX)) localStorage.removeItem(key);
    }
  } catch {
    // Nothing was stored, then.
  }
}
