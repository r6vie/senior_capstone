import { type ReactNode, useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { usePageTitle } from "../../ui/usePageTitle";
import "./Legal.css";

// The Terms of Use and the Privacy Policy (board LegalPage, approved by Josef 2026-12-08; docs/design/system.md,
// "Build handoff: the Terms of Use and Privacy Policy pages"). The sign-in pages' language: the title on paper, a band
// of dots in the page's colour rising to an ink rule, then one serif column with a switch between the two.

export type LegalSection = { id: string; heading: string; body: ReactNode };

const PAGES = [
  { kind: "terms", to: "/terms", label: "Terms of Use" },
  { kind: "privacy", to: "/privacy", label: "Privacy Policy" },
] as const;

export function LegalPage({
  kind,
  updated,
  sections,
}: {
  kind: "terms" | "privacy";
  /** The month and year only, never the day. */
  updated: ReactNode;
  sections: LegalSection[];
}) {
  const title = PAGES.find((page) => page.kind === kind)?.label ?? "";
  usePageTitle(title);
  // Arriving at a section (/privacy#delete): the shell has just put the new page at its top, so go on to the section.
  const { hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView({ block: "start" });
  }, [hash]);
  return (
    <main className="legal" data-kind={kind}>
      <header className="legal-col legal-head">
        <h1 className="legal-title">{title}</h1>
        <p className="legal-updated">Updated {updated}</p>
      </header>
      <div className="legal-band" aria-hidden="true" />
      <div className="legal-col">
        <nav className="legal-switch" aria-label="Terms and privacy">
          {PAGES.map((page) =>
            page.kind === kind ? (
              <span key={page.kind} aria-current="page">
                {page.label}
              </span>
            ) : (
              <Link key={page.kind} to={page.to}>
                {page.label}
              </Link>
            ),
          )}
        </nav>
        {sections.map((section) => (
          <section key={section.id} id={section.id} aria-labelledby={`${section.id}-h`}>
            <h2 id={`${section.id}-h`}>{section.heading}</h2>
            {section.body}
          </section>
        ))}
      </div>
    </main>
  );
}

/** A fact or policy Josef still has to decide. Shown in the text, plainly marked, until it's filled in. */
export function ToDecide({ children }: { children: ReactNode }) {
  return <span className="legal-todo">[To decide: {children}]</span>;
}

/** The one address for terms and privacy questions, data requests and take-downs. Every mention uses this, so
 * filling it in once fills it in everywhere. */
export const CONTACT_EMAIL = <ToDecide>contact email</ToDecide>;

/** The date both pages were last changed. */
export const LEGAL_UPDATED = "December 2026";
