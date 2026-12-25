export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type ValidationItem = { loc?: unknown[]; msg?: string };

/** FastAPI sends detail as a string, or as a list for validation errors. */
export function detailMessage(error: unknown): string | null {
  if (!error || typeof error !== "object") {
    return typeof error === "string" && error ? error : null;
  }

  const detail = (error as { detail?: unknown }).detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const parts = (detail as ValidationItem[]).map((item) => {
      const field = Array.isArray(item.loc)
        ? item.loc.filter((part) => part !== "body").join(" > ")
        : "";

      return field ? `${field}: ${item.msg ?? "invalid"}` : (item.msg ?? "invalid");
    });

    return parts.join("; ") || null;
  }

  return null;
}

export function errorText(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }

  return "Something went wrong.";
}
