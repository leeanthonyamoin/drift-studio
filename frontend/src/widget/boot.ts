// Starts the Drift Studio widget once per page. Used by the embeddable entry
// (drift-chat.ts) and by this site's own pages.

import { ChatApi } from "./api";
import { ChatHistory } from "./history";
import { mountWidget, type Widget } from "./panel";
import css from "./widget.css?inline";

declare global {
  interface Window {
    driftChat?: Widget;
  }
}

/**
 * @param apiBase  The backend's address ("" = this site, through its /api proxy).
 * @param assetBase  Where /brand/drift-mark.png and /privacy are served (the frontend's origin).
 */
export function startWidget(apiBase: string, assetBase: string): Widget {
  if (window.driftChat) return window.driftChat; // embedded twice, or a page re-rendered
  window.driftChat = mountWidget({
    api: new ChatApi(apiBase),
    history: new ChatHistory(),
    css,
    logoUrl: new URL("/brand/drift-mark.png", assetBase).href,
    title: "Drift Studio",
    subtitle: "Classes · workshops · Zumba · rentals",
    greeting:
      "Hi! I'm the Drift Studio assistant. I can book a dance class for you, and help with workshops, Zumba and renting the studio for rehearsals or events. What would you like to know?",
    suggestions: ["What does Drift Studio offer?", "Classes this week", "Book a class", "Can I rent the studio for an event?", "Where is the studio?"],
    notice: "Demo assistant. Nothing here is a real booking. Anything you share is saved for this demo only.",
    privacyUrl: new URL("/privacy", assetBase).href,
  });
  return window.driftChat;
}
