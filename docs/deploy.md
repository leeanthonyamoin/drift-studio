# Deploy for free

The site runs on Cloudflare Workers, the backend on Render and the database on Neon, all on free plans. The AI chat is off, because it needs the assistant service.

```mermaid
flowchart LR
    V[Visitor] --> W[Cloudflare Worker: site files]
    W -->|/api/*| B[Render: backend]
    B --> DB[(Neon: Postgres)]
```

Push the repo to GitHub first. Then make up one long random string for `PROXY_TOKEN`; it goes in both Render and Cloudflare. This prints one:

```powershell
[guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

## 1. Database on Neon

1. Create a project in the Singapore region.
2. Copy its connection string with **connection pooling off**. It starts with `postgresql://`.

## 2. Backend on Render

1. Choose **New > Blueprint** and pick this repo. Render reads [render.yaml](../render.yaml).
2. Fill in what it asks for:

| Setting | Value |
|---|---|
| `DATABASE_URL` | Neon's connection string, as copied |
| `ADMIN_PASSWORD` | A strong password for the owner screens (empty switches them off) |
| `OWNER_ALLOWED_ORIGINS` | `https://example.com` for now; step 4 changes it |
| `PROXY_TOKEN` | Your random string |

3. When it's live, open `https://<your-backend>.onrender.com/healthz`. It answers `{"status":"ok"}`.

Don't create a Render Postgres database: the free one expires after 30 days.

## 3. Site on Cloudflare

1. In **Workers & Pages**, create a Worker from this GitHub repo, named `drift-studio`.
2. Set the root directory to `frontend`, the build command to `npm run build` and the deploy command to `npx wrangler deploy`.
3. After the first deploy, open the Worker's **Settings > Variables and Secrets** and add:

| Setting | Type | Value |
|---|---|---|
| `BACKEND_URL` | Text | `https://<your-backend>.onrender.com` |
| `PROXY_TOKEN` | Secret | The same random string as on Render |

These are the running Worker's settings, not the build's.

## 4. Connect the two

In Render, set `OWNER_ALLOWED_ORIGINS` to the site's address, such as `https://drift-studio.<you>.workers.dev`, with no slash at the end. Without it, owner login answers "Cross-site request blocked." If you add your own domain later, list both, separated by a comma.

## 5. Check it

- The home page shows, and `/classes` opens directly from the address bar.
- You can book a class, and its spots go down.
- You can log in at `/owner_login` and delete that test booking.

## Good to know

- **It sleeps.** After 15 idle minutes, the next visit waits about a minute for data. The site shows a notice while it waits.
- **The sample classes end on June 20, 2027.** Add classes on the owner screens, or make a new schedule with `python -m scripts.make_demo_catalog --weeks 26` in `backend`. An existing database keeps its old classes until you run `python -m scripts.seed --force` against it, which also replaces the owner's edits to studio details, FAQs and classes.
- **Turning the chat on** takes three steps: run `assistant` as a second Render service, set `ASSISTANT_URL` and `ASSISTANT_SERVICE_TOKEN` on the backend, and set `VITE_CHAT_ENABLED=true` in Cloudflare's **build** variables. OpenAI charges for use, and the first message after idle can fail while both services wake.
