import { afterEach } from "vitest";
import { forgetPages } from "../api/remember";

// What a tab remembers between visits must not carry from one test into the next.
afterEach(() => forgetPages());
