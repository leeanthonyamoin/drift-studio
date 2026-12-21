// Entry point. Embed with:
//   <script type="module" src="https://<app>/static/widget/drift-chat.js" data-api="https://<app>"></script>
// Reads its settings, then mounts the widget. All behaviour lives in api.js, history.js, render.js and panel.js.

import { ChatApi } from "./api.js";
import { ChatHistory } from "./history.js";
import { mountWidget } from "./panel.js";

const moduleUrl = new URL(import.meta.url);
const tag = [...document.querySelectorAll("script[src]")].find((s) => new URL(s.src, location.href).href === moduleUrl.href);
const apiBase = (tag?.dataset.api || moduleUrl.origin).replace(/\/$/, "");

function boot() {
  if (document.getElementById("drift-chat-widget")) return; // embedded twice
  window.driftChat = mountWidget({
    api: new ChatApi(apiBase),
    history: new ChatHistory(),
    cssUrl: new URL("./widget.css", import.meta.url).href,
    logoUrl: new URL("../brand/drift-mark.png", import.meta.url).href,
    title: "Drift Studio",
    subtitle: "Classes · workshops · Zumba · rentals",
    greeting:
      "Hi! I'm the Drift Studio assistant. I can help with dance classes, workshops, Zumba and renting the studio for rehearsals or events. What would you like to know?",
    suggestions: ["What does Drift Studio offer?", "Classes this week", "Can I rent the studio for an event?", "Where is the studio?"],
    notice: "Demo assistant. Nothing here is a real booking. Anything you share is saved for this demo only.",
  });
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
else boot();
