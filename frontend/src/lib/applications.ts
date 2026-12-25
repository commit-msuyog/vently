import type { Application, FillItem, FillResult } from "../api/types";

export type StepState = "done" | "active" | "todo" | "failed";

export type Step = { key: string; title: string; state: StepState; hint: string };

export function isRunning(application: Application): boolean {
  return (
    application.preparation_status === "running" ||
    application.fill_status === "running"
  );
}

/** The four steps of an application and where the user is. */
export function stepsFor(application: Application): Step[] {
  const prepared = application.preparation_status === "prepared";
  const approved = application.review_status === "approved";
  const filled = application.fill_status === "filled";
  const applied = application.status !== "saved";

  const prepare: Step = {
    key: "prepare",
    title: "Prepare",
    state: prepared
      ? "done"
      : application.preparation_status === "failed"
        ? "failed"
        : "active",
    hint:
      application.preparation_status === "running"
        ? "Reading the application form…"
        : "Open the form and match it to your profile.",
  };

  const review: Step = {
    key: "review",
    title: "Review cover letter",
    state: !prepared ? "todo" : approved ? "done" : "active",
    hint: "Edit the letter, then approve it.",
  };

  const fill: Step = {
    key: "fill",
    title: "Fill the form",
    state: !approved
      ? "todo"
      : filled
        ? "done"
        : application.fill_status === "failed"
          ? "failed"
          : "active",
    hint:
      application.fill_status === "running"
        ? "Filling the form…"
        : "Vently fills what it can and leaves the rest to you.",
  };

  const submit: Step = {
    key: "submit",
    title: "Submit and track",
    state: applied ? "done" : filled ? "active" : "todo",
    hint: "Check the form, submit it yourself, then mark it as applied.",
  };

  return [prepare, review, fill, submit];
}

/** One word for where an application is, for lists. */
export function progressOf(application: Application): string {
  if (application.fill_status !== "not_started") return application.fill_status;

  if (application.review_status === "approved" || application.review_status === "rejected") {
    return application.review_status;
  }

  if (application.preparation_status === "prepared") return "pending_review";

  return application.preparation_status;
}

export function fieldLabel(item: FillItem): string {
  const field = item.field ?? {};

  return field.label || field.placeholder || field.name || field.id || "Unnamed field";
}

/** Fields the user still has to do by hand after a fill. */
export function fieldsNeedingYou(result: FillResult | undefined): FillItem[] {
  const seen = new Set<string>();

  return (result?.results ?? []).filter((item) => {
    if (item.status !== "skipped" && item.status !== "failed") return false;

    // a radio group is one field per option, list it once
    const key = `${fieldLabel(item)}|${item.reason ?? ""}`;

    if (seen.has(key)) return false;

    seen.add(key);
    return true;
  });
}

export function filledCount(result: FillResult | undefined): number {
  if (!result) return 0;

  return (result.filled ?? 0) + (result.uploaded ?? 0) + (result.selected ?? 0);
}

export function asFillResult(value: unknown): FillResult | undefined {
  if (value && typeof value === "object") {
    return value as FillResult;
  }

  return undefined;
}

export function prettyStatus(value: string): string {
  const text = value.replace(/_/g, " ");

  return text.charAt(0).toUpperCase() + text.slice(1);
}
