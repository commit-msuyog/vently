import "@testing-library/jest-dom/vitest";

// tests decide what the "server" answers; the api client keeps this wrapper
export const fetchMock = vi.fn();

globalThis.fetch = ((...args: Parameters<typeof fetch>) =>
  fetchMock(...args)) as typeof fetch;
