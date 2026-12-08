import { Link } from "react-router-dom";
import { LegalPage, type LegalSection, ToDecide } from "./LegalPage";

// Written from docs/trove.md and what the code does. The rules here are the product's own (full names, contact on a
// yes, messages only inside a checkout); a rule that changes there changes here.
const SECTIONS: LegalSection[] = [
  {
    id: "about",
    heading: "About these terms",
    body: (
      <>
        <p>
          These terms are the rules for using Trove. Trove is run by{" "}
          <ToDecide>the person or organization that runs Trove</ToDecide>. By joining Trove you agree to them.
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
          Anyone may join with an email address they can receive mail at; Trove sends a code to confirm it.
          You must be at least <ToDecide>minimum age</ToDecide> years old.
        </p>
        <p>
          Your book shows the name you join with. Whether it must be your real name:{" "}
          <ToDecide>real-name rule</ToDecide>. Keep your password to yourself; you are responsible for what is
          done with your account.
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
        <p>
          Who owns what you write, and what Trove may do with it:{" "}
          <ToDecide>ownership and licence of member content</ToDecide>.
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
          The meeting is between the two of you. Trove doesn’t host the call or check who you meet. Meet as
          you would anyone you don’t know yet, and leave if something feels wrong.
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
          What the team does with a report: <ToDecide>how reports are handled</ToDecide>.
        </p>
      </>
    ),
  },
  {
    id: "ending",
    heading: "Leaving Trove",
    body: (
      <p>
        You can delete your account in Settings at any time; the{" "}
        <Link to="/privacy#delete">Privacy Policy</Link> says what goes with it. When Trove may suspend or
        close an account that breaks these terms: <ToDecide>suspension policy</ToDecide>.
      </p>
    ),
  },
  {
    id: "liability",
    heading: "No guarantees",
    body: (
      <p>
        <ToDecide>disclaimer of warranties and limit of liability</ToDecide>
      </p>
    ),
  },
  {
    id: "law",
    heading: "Governing law",
    body: (
      <p>
        <ToDecide>governing law and where disputes are heard</ToDecide>
      </p>
    ),
  },
  {
    id: "changes",
    heading: "Changes to these terms",
    body: (
      <p>
        These terms may change as Trove does. How members are told:{" "}
        <ToDecide>how changes are announced</ToDecide>.
      </p>
    ),
  },
  {
    id: "contact",
    heading: "Contact",
    body: (
      <p>
        Questions about these terms go to <ToDecide>a contact email</ToDecide>.
      </p>
    ),
  },
];

export function TermsPage() {
  return <LegalPage kind="terms" updated={<ToDecide>month and year</ToDecide>} sections={SECTIONS} />;
}
