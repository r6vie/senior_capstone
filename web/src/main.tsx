import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";
import { ErrorBoundary, PageBroke } from "./ui/ErrorBoundary";
import { watchFocusRings } from "./ui/focusRings";
import "./ui/fonts/fonts.css";
import "./ui/styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html is missing the #root element.");

watchFocusRings();
createRoot(root).render(
  <StrictMode>
    {/* The last net, outside the router: a plain link home reloads the app from scratch. */}
    <ErrorBoundary fallback={PageBroke}>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
