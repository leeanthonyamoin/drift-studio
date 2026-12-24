# Deploy for free

The site runs on Cloudflare Workers, the backend on Render and the database on Neon, all on free plans. The AI chat is off until you [turn it on](#turn-the-chat-on-optional).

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
| `ADMIN_PASSWORD` | A strong password (12+ characters) for the owner screens. It makes the login `admin` on the first start (empty leaves the owner screens off) |
| `OWNER_ALLOWED_ORIGINS` | `https://example.com` for now; step 4 changes it |
| `PROXY_TOKEN` | Your random string (32+ characters) |

`OWNER_TOTP_SECRET` and `ALERT_WEBHOOK_URL` can stay empty; see [extra protection](#extra-protection-recommended).

The backend refuses to start if one of these is unsafe; its log says which.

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

These are the running Worker's settings, not the build's. With `PROXY_TOKEN` set on Render, the backend refuses API requests that don't come through the Worker, so a missing or different value here makes every page say "Please use the website."

## 4. Connect the two

In Render, set `OWNER_ALLOWED_ORIGINS` to the site's address, such as `https://drift-studio.<you>.workers.dev`, with no slash at the end. Without it, owner login answers "Cross-site request blocked." If you add your own domain later, list both, separated by a comma.

## 5. Check it

- The home page shows, and `/classes` opens directly from the address bar.
- You can book a class, and its spots go down.
- You can log in at `/owner_login` and delete that test booking.

## Turn the chat on (optional)

The chat needs the assistant running as a second Render service. OpenAI charges for every reply.

1. In Render, choose **New > Blueprint**, pick this repo again and set **Blueprint Path** to `assistant/render.yaml`.
2. Fill in `OPENAI_API_KEY`, `OPENAI_MODEL` and `OPENAI_REASONING_EFFORT` (`none` for `gpt-6-luna`).
3. When it's live, open the new service's **Environment** page and copy `ASSISTANT_SERVICE_TOKEN`, which Render made.
4. On the **backend** service, add:

| Setting | Value |
|---|---|
| `ASSISTANT_URL` | `https://<your-assistant>.onrender.com` |
| `ASSISTANT_SERVICE_TOKEN` | The value you copied |
| `CHAT_ENABLED` | `true` |
| `CHAT_MESSAGES_PER_DAY` | Optional: the most messages a day from all visitors together (500 if not set) |

5. In Cloudflare, add `VITE_CHAT_ENABLED` = `true` to the Worker's **build** variables and deploy again.

To turn the chat off, set `CHAT_ENABLED` to `false` on the backend, which stops new OpenAI charges, and `VITE_CHAT_ENABLED` to `false` in Cloudflare, which hides it from the site.

The assistant sleeps too, so the first message after a quiet spell can fail while it wakes. Free Render services share 750 hours a month.

## Change the owner login

The login lives in the database, with the password hashed. `ADMIN_PASSWORD` only makes the first one, so changing it later does nothing, and you can delete it from Render once you've logged in.

To change the password, run this in `backend` on your computer:

```powershell
$env:DATABASE_URL = "<Neon's connection string>"
.venv\Scripts\python -m scripts.set_password
```

It asks for the new password and logs out every open session. Close that terminal afterwards, so later commands don't reach the live database.

## Extra protection (recommended)

**Two-step login.** In `backend`, run `.venv\Scripts\python -m scripts.totp_secret`. Add the key to an authenticator app, then set it as `OWNER_TOTP_SECRET` on Render.

**Alerts.** Make a webhook in a Discord channel (**Edit channel > Integrations**) or in Slack, and set its address as `ALERT_WEBHOOK_URL` on Render. It hears about server errors and repeated failed logins, at most once every 15 minutes each, with no visitor details.

**Backups.** Neon's free plan only goes back 6 hours. With Docker running, `scripts/backup.py` saves an encrypted copy on your computer, test-restores it, and deletes copies older than 30 days. Create `backend\.env.backup` (git ignores it):

```
BACKUP_DATABASE_URL=<Neon's connection string>
BACKUP_PASSPHRASE=<20 or more random characters, also saved in your password manager>
```

Try it in `backend`:

```powershell
.venv\Scripts\python -m scripts.backup --to "$HOME\Backups\drift-studio"
```

Then run it every night at 8 PM (the computer must be on, with Docker running):

```powershell
$run = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\python.exe" -Argument "-m scripts.backup --to `"$HOME\Backups\drift-studio`"" -WorkingDirectory "$PWD"
Register-ScheduledTask -TaskName "Drift Studio backup" -Action $run -Trigger (New-ScheduledTaskTrigger -Daily -At 8pm)
```

## Good to know

- **It sleeps.** After 15 idle minutes, the next visit waits about a minute for data. The site shows a notice while it waits.
- **The sample classes end on June 20, 2027.** Add classes on the owner screens, or make a new schedule with `python -m scripts.make_demo_catalog --weeks 26` in `backend`. An existing database keeps its old classes until you run `python -m scripts.seed --force` against it, which also replaces the owner's edits to studio details, FAQs and classes.
