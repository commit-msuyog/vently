import { ApiError, detailMessage, errorText } from "./errors";

describe("detailMessage", () => {
  it("reads a plain detail", () => {
    expect(detailMessage({ detail: "Not eligible: needs 3 years" })).toBe(
      "Not eligible: needs 3 years",
    );
  });

  it("joins validation errors with their field", () => {
    expect(
      detailMessage({
        detail: [
          { loc: ["body", "github_url"], msg: "Enter a valid web link" },
          { loc: ["body", "graduation_year"], msg: "Input should be >= 1990" },
        ],
      }),
    ).toBe("github_url: Enter a valid web link; graduation_year: Input should be >= 1990");
  });

  it("handles items without a location", () => {
    expect(detailMessage({ detail: [{ msg: "bad" }] })).toBe("bad");
  });

  it("returns null when there is nothing to show", () => {
    expect(detailMessage(undefined)).toBeNull();
    expect(detailMessage({})).toBeNull();
    expect(detailMessage({ detail: [] })).toBeNull();
  });

  it("accepts a plain string", () => {
    expect(detailMessage("oops")).toBe("oops");
  });
});

it("errorText falls back for unknown errors", () => {
  expect(errorText(new ApiError(409, "Already running"))).toBe("Already running");
  expect(errorText("weird")).toBe("Something went wrong.");
});
