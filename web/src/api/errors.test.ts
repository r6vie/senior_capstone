import { authFormProblem, errorMessage, FIELD_LINES } from "./errors";

describe("errorMessage", () => {
  it("passes plain messages through", () => {
    expect(errorMessage({ detail: "Incorrect email or password." })).toBe("Incorrect email or password.");
  });

  it("shows a validation message without the field's API name", () => {
    const body = {
      detail: [
        { type: "value_error", loc: ["body", "linkedin_url"], msg: "Use the link to your LinkedIn profile." },
      ],
    };
    expect(errorMessage(body)).toBe("Use the link to your LinkedIn profile.");
  });

  it('drops pydantic\'s "Value error" prefix from our own validators', () => {
    const body = {
      detail: [{ type: "value_error", loc: ["body", "phone"], msg: "Value error, Enter a phone number." }],
    };
    expect(errorMessage(body)).toBe("Enter a phone number.");
  });

  it("never shows Pydantic's own words: the auth fields are said in a member's", () => {
    const issue = (type: string, field: string, msg: string, input: unknown = "x") => ({
      type,
      loc: ["body", field],
      msg,
      input,
    });
    expect(
      errorMessage({
        detail: [
          issue("too_short", "password", "Value should have at least 12 items after validation, not 5"),
        ],
      }),
    ).toBe("Your password needs at least 12 characters.");
    expect(
      errorMessage({
        detail: [
          issue(
            "value_error",
            "email",
            "value is not a valid email address: An email address must have an @-sign.",
            "",
          ),
          issue("too_short", "password", "Value should have at least 1 item after validation, not 0", ""),
        ],
      }),
    ).toBe("Enter your email address. Your password needs at least 12 characters.");
    expect(
      errorMessage({
        detail: [
          issue("string_too_short", "first_name", "String should have at least 1 character", ""),
          issue("string_too_short", "last_name", "String should have at least 1 character", ""),
        ],
      }),
    ).toBe("Enter your first and last name.");
    expect(
      errorMessage({ detail: [issue("value_error", "email", "value is not a valid email address")] }),
    ).toBe(FIELD_LINES.emailInvalid);
    expect(
      errorMessage({ detail: [issue("string_pattern_mismatch", "code", "String should match pattern")] }),
    ).toBe(FIELD_LINES.code);
  });

  it("says any other built-in check plainly", () => {
    const body = (type: string) => ({
      detail: [{ type, loc: ["body", "text"], msg: "String should have at most 4000 characters" }],
    });
    expect(errorMessage(body("string_too_long"))).not.toMatch(/String should/);
    expect(errorMessage(body("int_parsing"))).not.toMatch(/String should/);
  });

  it("falls back for anything else", () => {
    expect(errorMessage(undefined)).toBe("Something went wrong. Please try again.");
  });
});

describe("authFormProblem", () => {
  it("finds what's missing before anything is sent, in order", () => {
    expect(authFormProblem({ firstName: " ", lastName: "Lee", email: "a@b.co", password: "x" })).toBe(
      FIELD_LINES.names,
    );
    expect(authFormProblem({ email: "", password: "" })).toBe(FIELD_LINES.email);
    expect(authFormProblem({ email: "nobody", password: "x" })).toBe(FIELD_LINES.emailInvalid);
    expect(authFormProblem({ email: "a@b.co", password: "" })).toBe(FIELD_LINES.passwordMissing);
    expect(authFormProblem({ email: "a@b.co", password: "short", newPassword: true })).toBe(
      FIELD_LINES.password,
    );
    expect(authFormProblem({ email: "a@b.co", code: "123" })).toBe(FIELD_LINES.code);
    expect(authFormProblem({ email: "a@b.co", password: "a long enough one", newPassword: true })).toBeNull();
  });
});
