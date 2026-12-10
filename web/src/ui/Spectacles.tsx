// The Librarian's mark (docs/design/system.md, "The Librarian's mark: the spectacles", Josef 2026-12-07): square
// reading glasses as one solid shape in ink, already leaning like the lettering, its viewBox cut to the true bounds.
// It marks the Librarian's words only: its line on a pick, its question, and its reading dots. Never red.

const SPECTACLES =
  "M13.8 0.2L11.3 1.0L8.9 2.2L6.7 3.8L4.9 5.8L3.4 8.0L2.3 10.5L1.8 13.0L0.1 27.0L0.0 29.5L0.4 32.0L1.4 34.2L2.7 36.2L4.5 37.8L6.6 39.0L9.0 39.8L11.5 40.0L32.5 40.0L35.0 39.8L37.6 39.0L40.0 37.8L42.1 36.2L44.0 34.2L45.5 32.0L46.5 29.5L47.1 27.0L48.0 19.0L58.0 19.0L57.1 27.0L57.0 29.5L57.4 32.0L58.4 34.2L59.7 36.2L61.5 37.8L63.6 39.0L66.0 39.8L68.5 40.0L89.5 40.0L92.0 39.8L94.6 39.0L97.0 37.8L99.1 36.2L101.0 34.2L102.5 32.0L103.5 29.5L104.1 27.0L105.8 13.0L105.8 10.5L105.4 8.0L104.5 5.8L103.1 3.8L101.3 2.2L99.2 1.0L96.9 0.2L94.4 0.0L73.4 0.0L70.8 0.2L68.3 1.0L65.9 2.2L63.7 3.8L61.9 5.8L60.4 8.0L60.3 8.2L60.0 8.1L59.4 8.0L49.4 8.0L48.8 8.1L48.4 8.2L48.4 8.0L47.5 5.8L46.1 3.8L44.3 2.2L42.2 1.0L39.9 0.2L37.4 0.0L16.4 0.0ZM91.5 11.8L92.1 12.2L92.6 12.7L93.1 13.3L93.4 14.0L93.5 14.7L93.5 15.5L92.4 24.5L92.2 25.3L91.9 26.0L91.4 26.7L90.8 27.3L90.2 27.8L89.4 28.2L88.7 28.4L87.9 28.5L72.9 28.5L72.1 28.4L71.4 28.2L70.7 27.8L70.2 27.3L69.8 26.7L69.5 26.0L69.3 25.3L69.4 24.5L70.5 15.5L70.6 14.7L71.0 14.0L71.4 13.3L72.0 12.7L72.7 12.2L73.4 11.8L74.2 11.6L75.0 11.5L90.0 11.5L90.7 11.6ZM34.5 11.8L35.1 12.2L35.6 12.7L36.1 13.3L36.4 14.0L36.5 14.7L36.5 15.5L35.4 24.5L35.2 25.3L34.9 26.0L34.4 26.7L33.8 27.3L33.2 27.8L32.4 28.2L31.7 28.4L30.9 28.5L15.9 28.5L15.1 28.4L14.4 28.2L13.7 27.8L13.2 27.3L12.8 26.7L12.5 26.0L12.3 25.3L12.4 24.5L13.5 15.5L13.6 14.7L14.0 14.0L14.4 13.3L15.0 12.7L15.7 12.2L16.4 11.8L17.2 11.6L18.0 11.5L33.0 11.5L33.7 11.6Z";

/** Set at .62em of the text beside it, so it sizes with that text. */
export function Spectacles({ className }: { className?: string }) {
  return (
    <svg
      className={className ? `spectacles ${className}` : "spectacles"}
      viewBox="-0.6 -0.6 107 41.2"
      aria-hidden="true"
      focusable="false"
    >
      <path d={SPECTACLES} fillRule="evenodd" fill="currentColor" />
    </svg>
  );
}
