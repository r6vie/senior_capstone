import { Component, type ErrorInfo, type ReactNode } from "react";
import { ErrorPage } from "./ErrorPage";

// A bug in one page shouldn't blank the whole app. Inside the shell this keeps the top bar and replaces only
// the page; around the whole app it is the last net. `resetKey` (the page's address) clears it on navigation.

type Props = {
  children: ReactNode;
  resetKey?: string;
  /** What to show instead of the page; gets a function that tries the page again. */
  fallback: (retry: () => void) => ReactNode;
};

export class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Kept in the console for whoever is debugging; the member sees a plain sentence.
    console.error(error, info.componentStack);
  }

  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) this.setState({ failed: false });
  }

  retry = () => this.setState({ failed: false });

  render() {
    return this.state.failed ? this.props.fallback(this.retry) : this.props.children;
  }
}

/** The page shown when a page breaks: the sitewide "Something broke" (ErrorPage). A bug in the page has no request,
 *  so no Ref. */
export function PageBroke(retry: () => void) {
  return <ErrorPage kind="broke" onRetry={retry} />;
}
