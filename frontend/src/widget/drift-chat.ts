// The embeddable widget. Put this on any page, before </body>:
//   <script type="module" src="https://<frontend>/widget/drift-chat.js" data-api="https://<backend>"></script>
// data-api is the backend's address; leave it out when the page's own site proxies /api.
// The backend must list the page's site in WIDGET_ALLOWED_ORIGINS.

import { startWidget } from "./boot";

const scriptUrl = new URL(import.meta.url);
const tag = [...document.querySelectorAll<HTMLScriptElement>("script[src]")].find(
  (s) => new URL(s.src, location.href).pathname === scriptUrl.pathname,
);
const apiBase = (tag?.dataset.api ?? "").replace(/\/$/, "");

function boot(): void {
  startWidget(apiBase, scriptUrl.origin);
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
else boot();
