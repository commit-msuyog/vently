import type { ReactNode } from "react";

import { errorText } from "../api/errors";
import { prettyStatus } from "../lib/applications";

type Tone = "good" | "bad" | "warn" | "info" | "muted";

export function Badge({ tone = "muted", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function StatusBadge({ value }: { value: string }) {
  const tone: Tone =
    value === "running"
      ? "info"
      : value === "failed" || value === "rejected"
        ? "bad"
        : value === "prepared" ||
            value === "filled" ||
            value === "approved" ||
            value === "applied" ||
            value === "offer"
          ? "good"
          : value === "pending_review" || value === "interview"
            ? "warn"
            : "muted";

  return <Badge tone={tone}>{prettyStatus(value)}</Badge>;
}

export function ErrorBanner({ error }: { error: unknown }) {
  if (!error) return null;

  return (
    <p className="banner banner-error" role="alert">
      {errorText(error)}
    </p>
  );
}

export function Loading({ text = "Loading…" }: { text?: string }) {
  return <p className="muted">{text}</p>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}
