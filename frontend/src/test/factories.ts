import type { Application } from "../api/types";

export function makeApplication(overrides: Partial<Application> = {}): Application {
  return {
    id: 1,
    user_id: 1,
    job_id: 7,
    status: "saved",
    created_at: "2026-12-20T10:00:00Z",
    review_status: "not_started",
    preparation_status: "not_started",
    fill_status: "not_started",
    ...overrides,
  } as Application;
}
