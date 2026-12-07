// The Librarian's search events (docs/design/smart-search.md, "Recommended API and events"). The stream's events
// aren't in schema.ts yet, since the route that sends them is still being written (Trove AI); once it declares
// them, these come from the generated schema instead.

export type Decision = "answer" | "ask" | "nothing";

/** What kind of answer the question wants: one of the choices, a point on a scale, or any number of them. */
export type QuestionKind = "choose" | "scale" | "any";

export type Option = { label: string; book_ids: string[] };

export type Question = { question: string; options: Option[]; kind?: QuestionKind };

export type Pick = {
  book_id: string;
  chapter_id: string;
  chapter_title: string;
  sentence: string;
  why: string;
};

export type LibrarianEvent =
  | { event: "words"; data: { book_ids: string[] } }
  | { event: "decision"; data: { decision: Decision } }
  | { event: "question"; data: Question }
  | { event: "pick"; data: Pick }
  | { event: "heading"; data: { heading: string } }
  | { event: "done"; data: { decision: Decision } };

export type LibrarianRequest = { need: string; question?: string; reply?: string };
