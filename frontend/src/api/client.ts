import createClient from "openapi-fetch";

import { clearToken, getToken, UNAUTHORIZED_EVENT } from "../auth/token";
import { ApiError, detailMessage } from "./errors";
import type { paths } from "./schema";

// same origin unless VITE_API_URL says otherwise (the dev server proxies /api)
const baseUrl = import.meta.env.VITE_API_URL || window.location.origin;

export const api = createClient<paths>({ baseUrl });

api.use({
  onRequest({ request }) {
    const token = getToken();

    if (token) {
      request.headers.set("Authorization", `Bearer ${token}`);
    }

    return request;
  },
  onResponse({ response }) {
    // an expired token on a logged-in session sends the user back to login
    if (response.status === 401 && getToken()) {
      clearToken();
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }

    return response;
  },
});

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Returns the data, or throws an ApiError with the server's message. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await request;

  if (!response.ok || error !== undefined) {
    throw new ApiError(
      response.status,
      detailMessage(error) ?? (response.statusText || "Request failed"),
    );
  }

  return data as T;
}

/** The resume upload is multipart, so it uses fetch directly. */
export async function uploadResume(file: File): Promise<void> {
  const body = new FormData();
  body.append("file", file);

  const token = getToken();
  const response = await fetch(`${baseUrl}/api/v1/resumes/upload`, {
    method: "POST",
    body,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      detailMessage(error) ?? "Could not upload the resume.",
    );
  }
}
