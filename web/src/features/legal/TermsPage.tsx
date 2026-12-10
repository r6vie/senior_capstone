import { Link } from "react-router-dom";
import { CONTACT_EMAIL, LEGAL_UPDATED, LegalPage, type LegalSection } from "./LegalPage";

// Written from docs/trove.md and what the code does. The rules here are the product's own (full names, contact on a
// yes, messages only inside a checkout); a rule that changes there changes here.
const SECTIONS: LegalSection[] = [
  {
    id: "about",
    heading: "About these terms",
    body: (
      <>
        <p>
          These terms are the rules for using Trove. Trove is run by the Trove team, a team of students. By
          joining Trove you agree to them.
        </p>
        <p>
          Trove is an independent project. It is not part of, run by or endorsed by Case Western Reserve
          University.
        </p>
        <p>
          What Trove keeps about you, and who else handles it, is in the{" "}
          <Link to="/privacy">Privacy Policy</Link>.
        </p>
      </>
    ),
  },
  {
    id: "joining",
    heading: "Joining",
    body: (
      <>
        <p>
          You must be 16 or older to join. You need an email address you can receive mail at; Trove sends a
          code to confirm it.
        </p>
        <p>
          Join under your real full name. It appears on your book. Keep your password to yourself; you are
          responsible for what is done with your account.
        </p>
      </>
    ),
  },
  {
    id: "book",
    heading: "Your book",
    body: (
      <>
        <p>
          An interview with the Librarian, Trove’s AI, finds what you know and drafts a book from your own
          answers. A résumé, if you add one, only shapes the questions. Read your book before you put it on
          the shelf: the AI can get things wrong, and what your book says is yours to stand behind.
        </p>
        <p>
          Books on the shelf can be read by anyone, including people without an account, and show your full
          name. You can edit your book, take it off the shelf and put it back, or delete it with your account,
          at any time.
        </p>
      </>
    ),
  },
  {
    id: "content",
    heading: "What you write stays yours",
    body: (
      <>
        <p>
          You own what you write and say on Trove: your answers, your book and your messages. You give Trove
          permission to store it, to show it where Trove shows it (your book on the public shelf, a message to
          the person you wrote to), and to process it to run Trove, including with our AI provider.
        </p>
        <p>
          That permission ends when you delete the content or your account, except for copies kept for a short
          time in backups.
        </p>
      </>
    ),
  },
  {
    id: "checkouts",
    heading: "Checkouts and meetings",
    body: (
      <>
        <p>
          Checking out a book asks its author for a short video call. You need a book of your own on the shelf
          to check one out. The author can say yes or no; an unanswered checkout closes after 7 days. On a
          yes, you and the author see each other’s contact details and arrange a time.
        </p>
        <p>
          Trove doesn’t host the call. The author shares a link from a video service of their own, such as
          Zoom or Google Meet, and the call happens on that service, under its terms. Trove doesn’t check who
          you meet. Meet as you would anyone you don’t know yet, and leave if something feels wrong.
        </p>
      </>
    ),
  },
  {
    id: "use",
    heading: "Using Trove well",
    body: (
      <>
        <p>
          <strong>Messages exist only inside a checkout.</strong> There is no other way to write to a member,
          and contact details shared on a yes are for arranging and following up on that reading.
        </p>
        <p>Don’t:</p>
        <ul>
          <li>harass, threaten or demean anyone, in a message, a meeting or a book;</li>
          <li>
            use a checkout to sell something, recruit people into a scheme, or send unwanted promotions;
          </li>
          <li>pretend to be someone else, or join on someone else’s behalf;</li>
          <li>put other people’s private information in your book or your messages;</li>
          <li>share someone’s contact details, or use them for anything they didn’t agree to;</li>
          <li>copy the shelf in bulk, or use bots or scripts to read or use Trove;</li>
          <li>try to get into accounts or data that aren’t yours, or disrupt the service;</li>
          <li>post anything unlawful.</li>
        </ul>
      </>
    ),
  },
  {
    id: "reports",
    heading: "Reports and blocks",
    body: (
      <>
        <p>
          Either person on a checkout can report a problem to the Trove team. Only the team sees a report; the
          other person is never told why. A report can also close the checkout for both people at once, and an
          author can block a reader from checking out their book again. After any report, neither person can
          check out the other’s book again.
        </p>
        <p>
          The team reviews every report. It may take content down, stop two members from contacting each
          other, or close an account.
        </p>
      </>
    ),
  },
  {
    id: "ending",
    heading: "Leaving Trove",
    body: (
      <>
        <p>
          You can delete your account in Settings at any time; the{" "}
          <Link to="/privacy#delete">Privacy Policy</Link> says what goes with it.
        </p>
        <p>
          The Trove team may suspend or close an account that breaks these terms, to keep members safe, or
          when the law requires it. Where it reasonably can, the team tells you first.
        </p>
      </>
    ),
  },
  {
    id: "liability",
    heading: "No guarantees",
    body: (
      <>
        <p>
          Trove is provided as it is and as available, without warranties of any kind. The Trove team doesn’t
          promise that Trove will always work, be free of errors, or keep any book or message, and it doesn’t
          vouch for what members write or for the people you meet through it.
        </p>
        <p>
          To the fullest extent the law allows, the Trove team is not liable for any indirect or consequential
          loss, or for anything that happens in a meeting or between members, arising from your use of Trove.
        </p>
      </>
    ),
  },
  {
    id: "law",
    heading: "Governing law",
    body: (
      <p>
        These terms are governed by the laws of the State of Ohio, USA. Any dispute about them is heard in the
        courts of Cuyahoga County, Ohio.
      </p>
    ),
  },
  {
    id: "changes",
    heading: "Changes to these terms",
    body: (
      <p>
        These terms may change as Trove does. The date at the top of this page shows when they last changed.
        Before a significant change takes effect, members are told by email.
      </p>
    ),
  },
  {
    id: "contact",
    heading: "Contact",
    body: <p>Questions about these terms go to {CONTACT_EMAIL}.</p>,
  },
];

export function TermsPage() {
  return <LegalPage kind="terms" updated={LEGAL_UPDATED} sections={SECTIONS} />;
}
