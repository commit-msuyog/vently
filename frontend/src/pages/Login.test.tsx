import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";

import { AuthProvider } from "../auth/AuthContext";
import { getToken } from "../auth/token";
import { fetchMock } from "../test/setup";
import { json, serve } from "../test/server";
import Login from "./Login";

function renderLogin(state?: { from: string }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });

  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[{ pathname: "/login", state }]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/applications/3" element={<p>Application page</p>} />
            <Route path="/jobs" element={<p>Jobs page</p>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function fillAndSubmit(email: string, password: string) {
  const user = userEvent.setup();

  await user.type(screen.getByLabelText("Email"), email);
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Log in" }));
}

beforeEach(() => {
  fetchMock.mockReset();
  localStorage.clear();
});

it("logs in, keeps the token and returns to the page the user wanted", async () => {
  let sent: unknown;

  serve({
    "POST /api/v1/users/login": async (request) => {
      sent = await request.json();
      return json({ access_token: "abc123", token_type: "bearer" });
    },
    "GET /api/v1/users/me": () =>
      json({ id: 1, full_name: "Me", email: "me@example.com", created_at: "2026-01-01T00:00:00Z" }),
  });

  renderLogin({ from: "/applications/3" });
  await fillAndSubmit(" me@example.com ", "secret123");

  expect(await screen.findByText("Application page")).toBeInTheDocument();
  expect(sent).toEqual({ email: "me@example.com", password: "secret123" });
  expect(getToken()).toBe("abc123");
});

it("shows the server's message when the login fails", async () => {
  serve({
    "POST /api/v1/users/login": () => json({ detail: "Incorrect email or password" }, 401),
  });

  renderLogin();
  await fillAndSubmit("me@example.com", "wrong");

  expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
  expect(screen.getByRole("button", { name: "Log in" })).toBeEnabled();
  expect(getToken()).toBeNull();
});

it("goes to the jobs page by default", async () => {
  serve({
    "POST /api/v1/users/login": () => json({ access_token: "t", token_type: "bearer" }),
    "GET /api/v1/users/me": () =>
      json({ id: 1, full_name: "Me", email: "me@example.com", created_at: "2026-01-01T00:00:00Z" }),
  });

  renderLogin();
  await fillAndSubmit("me@example.com", "secret123");

  expect(await screen.findByText("Jobs page")).toBeInTheDocument();
});
