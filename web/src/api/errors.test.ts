import { errorMessage } from "./errors";

describe("errorMessage", () => {
  it("passes plain messages through", () => {
    expect(errorMessage({ detail: "Incorrect email or password." })).toBe("Incorrect email or password.");
  });

  it("shows a validation message without the field's API name", () => {
    const body = {
      detail: [{ loc: ["body", "linkedin_url"], msg: "Use the link to your LinkedIn profile." }],
    };
    expect(errorMessage(body)).toBe("Use the link to your LinkedIn profile.");
  });

  it('drops pydantic\'s "Value error" prefix from our own validators', () => {
    const body = { detail: [{ loc: ["body", "phone"], msg: "Value error, Enter a phone number." }] };
    expect(errorMessage(body)).toBe("Enter a phone number.");
  });

  it("falls back for anything else", () => {
    expect(errorMessage(undefined)).toBe("Something went wrong. Please try again.");
  });
});
