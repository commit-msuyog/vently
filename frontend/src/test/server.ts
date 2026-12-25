import { fetchMock } from "./setup";

export function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

type Handler = (request: Request) => Response | Promise<Response>;

/** Answer requests by "METHOD /path", anything else is a 404. */
export function serve(routes: Record<string, Handler>) {
  fetchMock.mockImplementation(async (input: Request | string, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(new URL(input, "http://test"), init);
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const handler = routes[key];

    return handler ? handler(request) : json({ detail: `no handler for ${key}` }, 404);
  });
}
