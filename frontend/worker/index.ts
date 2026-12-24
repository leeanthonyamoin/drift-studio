// The Cloudflare Worker in front of the site. Cloudflare serves the built files itself;
// only /api/* and paths that must not exist reach this code (see run_worker_first in wrangler.jsonc). Passing it on from
// the site's own address keeps the owner's session cookie first-party, like Vite's dev proxy.

export type Env = {
  /** The backend's address, e.g. https://drift-studio-backend.onrender.com */
  BACKEND_URL?: string;
  /** Shared with the backend, so it can believe the visitor IP sent along. */
  PROXY_TOKEN?: string;
};

const WAKING = "The demo server is still waking up. Please try again in a minute.";

function problem(status: number, detail: string): Response {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/api/")) return problem(404, "Not found.");
    if (!env.BACKEND_URL) return problem(503, "The demo server isn't connected yet.");

    const headers = new Headers(request.headers);
    // Never pass on a visitor's own copy of these. The backend's host sits behind Cloudflare too,
    // which replaces CF-Connecting-IP, so the visitor's IP travels in a header of our own.
    headers.delete("X-Proxy-Token");
    headers.delete("X-Visitor-IP");
    const ip = request.headers.get("CF-Connecting-IP");
    if (env.PROXY_TOKEN && ip) {
      headers.set("X-Proxy-Token", env.PROXY_TOKEN);
      headers.set("X-Visitor-IP", ip);
    }

    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    let res: Response;
    try {
      res = await fetch(new URL(url.pathname + url.search, env.BACKEND_URL), {
        method: request.method,
        headers,
        body: hasBody ? await request.arrayBuffer() : undefined,
        redirect: "manual",
      });
    } catch {
      return problem(503, WAKING);
    }
    // The host's own error page, not an answer from our API.
    const isJson = res.headers.get("Content-Type")?.includes("json");
    if (res.status >= 502 && res.status <= 504 && !isJson) return problem(503, WAKING);
    return res;
  },
};
