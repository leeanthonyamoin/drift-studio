import worker from "./index";

const ENV = { BACKEND_URL: "https://backend.example", PROXY_TOKEN: "secret" };

function upstream(answer: () => Response | Promise<Response>) {
  const mock = vi.fn(async (_url: URL, _init: RequestInit) => answer());
  vi.stubGlobal("fetch", mock);
  return mock;
}

afterEach(() => vi.unstubAllGlobals());

test("passes the request on with the visitor's IP and hands back the answer", async () => {
  const fetch = upstream(() => Response.json({ ok: true }, { status: 201, headers: { "Set-Cookie": "drift_owner=x; HttpOnly" } }));
  const res = await worker.fetch(
    new Request("https://site.example/api/v1/auth/login?a=1", {
      method: "POST",
      body: '{"username":"admin"}',
      headers: { "CF-Connecting-IP": "203.0.113.9", Origin: "https://site.example", Cookie: "drift_owner=y" },
    }),
    ENV,
  );
  const [url, init] = fetch.mock.calls[0];
  const headers = new Headers(init.headers);
  expect(String(url)).toBe("https://backend.example/api/v1/auth/login?a=1");
  expect(new TextDecoder().decode(init.body as ArrayBuffer)).toBe('{"username":"admin"}');
  expect(headers.get("X-Visitor-IP")).toBe("203.0.113.9");
  expect(headers.get("X-Proxy-Token")).toBe("secret");
  expect(headers.get("Origin")).toBe("https://site.example");
  expect(headers.get("Cookie")).toBe("drift_owner=y");
  expect(res.status).toBe(201);
  expect(res.headers.get("Set-Cookie")).toContain("drift_owner=x");
});

test("a visitor can't send the proxy headers themselves", async () => {
  const fetch = upstream(() => Response.json({}));
  const headers = { "X-Visitor-IP": "1.1.1.1", "X-Proxy-Token": "guess" };
  await worker.fetch(new Request("https://site.example/api/v1/public/home", { headers }), { BACKEND_URL: ENV.BACKEND_URL });
  const sent = new Headers(fetch.mock.calls[0][1].headers);
  expect(sent.get("X-Visitor-IP")).toBeNull();
  expect(sent.get("X-Proxy-Token")).toBeNull();
});

test("a sleeping or unset backend gets a readable message", async () => {
  const request = () => new Request("https://site.example/api/v1/public/home");
  upstream(() => new Response("<h1>Bad gateway</h1>", { status: 502, headers: { "Content-Type": "text/html" } }));
  const waking = await worker.fetch(request(), ENV);
  expect(waking.status).toBe(503);
  expect((await waking.json()).detail).toMatch(/waking up/);

  upstream(() => Promise.reject(new TypeError("network")));
  expect((await worker.fetch(request(), ENV)).status).toBe(503);
  expect((await (await worker.fetch(request(), {})).json()).detail).toMatch(/isn't connected/);
});

test("anything outside /api is a 404 and never reaches the backend", async () => {
  const fetch = upstream(() => Response.json({}));
  for (const path of ["/.env", "/.git/config", "/backup.zip"]) {
    expect((await worker.fetch(new Request(`https://site.example${path}`), ENV)).status).toBe(404);
  }
  expect(fetch).not.toHaveBeenCalled();
});

test("the API's own errors pass through", async () => {
  upstream(() => Response.json({ detail: "Database is down." }, { status: 503 }));
  const res = await worker.fetch(new Request("https://site.example/api/v1/public/home"), ENV);
  expect(await res.json()).toEqual({ detail: "Database is down." });
});
