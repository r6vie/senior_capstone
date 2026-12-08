import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { joinDraft, keepJoinDraft } from "../auth/joinReturn";
import { JoinAgreement, LegalShort } from "./LegalLinks";
import { PrivacyPage } from "./PrivacyPage";
import { TermsPage } from "./TermsPage";

function page(element: React.ReactElement) {
  return render(<MemoryRouter>{element}</MemoryRouter>);
}

describe("Legal pages", () => {
  afterEach(() => sessionStorage.clear());

  it("the privacy policy says what's public and that Trove isn't part of CWRU", () => {
    page(<PrivacyPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Privacy Policy" })).toBeTruthy();
    expect(screen.getByText("The shelf is public.")).toBeTruthy();
    expect(
      screen.getByText(/not part of, run by or endorsed by Case Western Reserve University/),
    ).toBeTruthy();
    expect(document.getElementById("delete")).toBeTruthy();
    expect(screen.getByText(/^Updated December 2026$/)).toBeTruthy();
    const open = screen.getAllByText(/^\[To decide:/).map((node) => node.textContent);
    expect(new Set(open)).toEqual(new Set(["[To decide: contact email]"]));
    expect(document.title).toBe("Privacy Policy · Trove");
  });

  it("the terms keep messages inside a checkout and mark what is still to decide", () => {
    page(<TermsPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Terms of Use" })).toBeTruthy();
    expect(screen.getByText("Messages exist only inside a checkout.")).toBeTruthy();
    expect(screen.getByText(/You must be 16 or older to join/)).toBeTruthy();
    expect(screen.getByText(/courts of Cuyahoga County, Ohio/)).toBeTruthy();
    // The contact email is the one thing left to decide, and every mention of it is the same placeholder.
    const open = screen.getAllByText(/^\[To decide:/).map((node) => node.textContent);
    expect(new Set(open)).toEqual(new Set(["[To decide: contact email]"]));
    // The switch: this page current, the other a link.
    const terms = within(screen.getByRole("navigation", { name: "Terms and privacy" }));
    expect(terms.getByText("Terms of Use").getAttribute("aria-current")).toBe("page");
    expect(terms.getByRole("link", { name: "Privacy Policy" }).getAttribute("href")).toBe("/privacy");
  });

  it("joining is the yes: one line under Create account, with both pages linked in the same tab", () => {
    page(<JoinAgreement />);
    expect(screen.getByText(/By joining you agree to the/)).toBeTruthy();
    const terms = screen.getByRole("link", { name: "Terms of Use" });
    expect(terms.getAttribute("href")).toBe("/terms");
    expect(terms.getAttribute("target")).toBeNull();
    expect(screen.getByRole("link", { name: "Privacy Policy" }).getAttribute("href")).toBe("/privacy");
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("the quiet places say just Terms and Privacy", () => {
    page(<LegalShort />);
    expect(screen.getByRole("link", { name: "Terms" }).getAttribute("href")).toBe("/terms");
    expect(screen.getByRole("link", { name: "Privacy" }).getAttribute("href")).toBe("/privacy");
  });

  it("a join form's fields are kept for coming back, never the password", () => {
    keepJoinDraft({ firstName: "Ingrid", lastName: "Solberg", email: "ingrid@example.com" });
    expect(joinDraft()).toEqual({ firstName: "Ingrid", lastName: "Solberg", email: "ingrid@example.com" });
    expect(sessionStorage.getItem("trove_join_draft")).not.toMatch(/password/);
    keepJoinDraft(null);
    expect(joinDraft()).toEqual({ firstName: "", lastName: "", email: "" });
  });
});
