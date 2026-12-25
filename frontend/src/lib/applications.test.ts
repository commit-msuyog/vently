import { makeApplication } from "../test/factories";
import {
  asFillResult,
  fieldLabel,
  fieldsNeedingYou,
  filledCount,
  isRunning,
  prettyStatus,
  progressOf,
  stepsFor,
} from "./applications";

const states = (overrides = {}) =>
  stepsFor(makeApplication(overrides)).map((step) => step.state);

describe("stepsFor", () => {
  it("starts at prepare", () => {
    expect(states()).toEqual(["active", "todo", "todo", "todo"]);
  });

  it("shows a failed prepare", () => {
    expect(states({ preparation_status: "failed" })).toEqual(["failed", "todo", "todo", "todo"]);
  });

  it("moves to review once prepared", () => {
    expect(states({ preparation_status: "prepared", review_status: "pending_review" })).toEqual([
      "done",
      "active",
      "todo",
      "todo",
    ]);
  });

  it("moves to fill once approved", () => {
    expect(
      states({ preparation_status: "prepared", review_status: "approved" }),
    ).toEqual(["done", "done", "active", "todo"]);
  });

  it("shows a failed fill", () => {
    expect(
      states({ preparation_status: "prepared", review_status: "approved", fill_status: "failed" }),
    ).toEqual(["done", "done", "failed", "todo"]);
  });

  it("asks the user to submit after a fill", () => {
    expect(
      states({ preparation_status: "prepared", review_status: "approved", fill_status: "filled" }),
    ).toEqual(["done", "done", "done", "active"]);
  });

  it("is finished once marked applied", () => {
    expect(
      states({
        preparation_status: "prepared",
        review_status: "approved",
        fill_status: "filled",
        status: "applied",
      }),
    ).toEqual(["done", "done", "done", "done"]);
  });

  it("does not offer a fill before approval even if the status says filled", () => {
    expect(states({ preparation_status: "prepared", fill_status: "filled" })[2]).toBe("todo");
  });
});

describe("isRunning", () => {
  it("is true while either task runs", () => {
    expect(isRunning(makeApplication({ preparation_status: "running" }))).toBe(true);
    expect(isRunning(makeApplication({ fill_status: "running" }))).toBe(true);
    expect(isRunning(makeApplication({ fill_status: "filled" }))).toBe(false);
  });
});

describe("progressOf", () => {
  it("picks the most advanced stage", () => {
    expect(progressOf(makeApplication())).toBe("not_started");
    expect(progressOf(makeApplication({ preparation_status: "running" }))).toBe("running");
    expect(progressOf(makeApplication({ preparation_status: "prepared" }))).toBe("pending_review");
    expect(
      progressOf(makeApplication({ preparation_status: "prepared", review_status: "approved" })),
    ).toBe("approved");
    expect(
      progressOf(
        makeApplication({ review_status: "approved", fill_status: "filled" }),
      ),
    ).toBe("filled");
  });
});

describe("fill results", () => {
  const result = {
    total_fields: 5,
    filled: 2,
    uploaded: 1,
    selected: 1,
    skipped: 1,
    results: [
      { field: { label: "First name" }, status: "filled" },
      { field: { name: "linkedin" }, status: "skipped", reason: "No matching candidate information." },
      { field: { id: "q9" }, status: "failed", reason: "boom" },
      { field: {}, status: "skipped" },
    ],
  };

  it("counts everything that was put in the form", () => {
    expect(filledCount(result)).toBe(4);
    expect(filledCount(undefined)).toBe(0);
  });

  it("lists what the user still has to do", () => {
    expect(fieldsNeedingYou(result).map(fieldLabel)).toEqual(["linkedin", "q9", "Unnamed field"]);
    expect(fieldsNeedingYou(undefined)).toEqual([]);
  });

  it("lists a radio group once", () => {
    const radios = {
      results: [
        { field: { name: "work_auth" }, status: "skipped", reason: "Manual review required." },
        { field: { name: "work_auth" }, status: "skipped", reason: "Manual review required." },
        { field: { name: "work_auth" }, status: "failed", reason: "different problem" },
      ],
    };

    expect(fieldsNeedingYou(radios)).toHaveLength(2);
  });

  it("prefers the label, then placeholder, name, id", () => {
    expect(fieldLabel({ field: { label: "L", name: "n" }, status: "x" })).toBe("L");
    expect(fieldLabel({ field: { placeholder: "p", name: "n" }, status: "x" })).toBe("p");
  });

  it("only accepts objects as fill results", () => {
    expect(asFillResult(null)).toBeUndefined();
    expect(asFillResult("x")).toBeUndefined();
    expect(asFillResult({ filled: 1 })).toEqual({ filled: 1 });
  });
});

it("makes statuses readable", () => {
  expect(prettyStatus("pending_review")).toBe("Pending review");
  expect(prettyStatus("applied")).toBe("Applied");
});
