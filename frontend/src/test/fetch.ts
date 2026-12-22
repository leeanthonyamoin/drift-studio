import { vi } from "vitest";

type Route = { status?: number; body?: unknown } | ((init: RequestInit | undefined) => { status?: number; body?: unknown });

/** Replace fetch with canned answers keyed by "METHOD /path" (path without /api/v1). Returns the mock. */
export function mockApi(routes: Record<string, Route>) {
  const mock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${init?.method ?? "GET"} ${url.pathname.replace(/^\/api\/v1/, "")}${url.search}`;
    const route = routes[key];
    if (!route) return new Response(JSON.stringify({ detail: `no mock for ${key}` }), { status: 500 });
    const { status = 200, body = {} } = typeof route === "function" ? route(init) : route;
    return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}
