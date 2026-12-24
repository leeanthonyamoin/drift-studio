// The widget's UI: a launcher bubble and a chat box, rendered in a shadow root
// so the host page's CSS can't change it. Talks to the backend only through `api`.

import { ChatError, type ChatApi } from "./api";
import type { ChatHistory, Kind } from "./history";
import { renderInline, renderReply } from "./render";
import { typeOut } from "./typeOut";

const ICON_CHAT =
  '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 3C6.5 3 2 6.9 2 11.7c0 2.5 1.2 4.7 3.2 6.3L4.5 21l3.6-1.8c1.2.4 2.5.6 3.9.6 5.5 0 10-3.9 10-8.7S17.5 3 12 3z"/></svg>';
const ICON_CLOSE =
  '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6.4 5 5 6.4 10.6 12 5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6L19 6.4 17.6 5 12 10.6z"/></svg>';

export type WidgetOptions = {
  api: ChatApi;
  history?: ChatHistory | null;
  css: string;
  logoUrl: string;
  title: string;
  greeting: string;
  suggestions: string[];
  notice: string;
  /** The site's privacy policy, linked after the notice. */
  privacyUrl: string;
};

export type Widget = {
  open: () => void;
  close: () => void;
  /** Open the chat and send a question, e.g. from an "Ask about this class" button. */
  ask: (text: string) => void;
  host: HTMLElement;
};

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Record<string, string> = {},
  children: (Node | string)[] = [],
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "html") node.innerHTML = v; // only used for the static icons above
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
}

export function mountWidget({ api, history = null, css, logoUrl, title, greeting, suggestions, notice, privacyUrl }: WidgetOptions): Widget {
  const host = el("div", { id: "drift-chat-widget" });
  const root = host.attachShadow({ mode: "open" });
  document.body.append(host);

  const log = el("div", { class: "log", role: "log", "aria-live": "polite" });
  const chips = el("div", { class: "chips", "aria-label": "Example questions" }, suggestions.map((s) => el("button", { type: "button" }, [s])));
  const input = el("textarea", { rows: "1", maxlength: "1000", placeholder: "Type your message…", "aria-label": "Your message" });
  const send = el("button", { type: "submit", class: "send" }, ["Send"]);
  const composer = el("form", { class: "composer", autocomplete: "off" }, [input, send]);
  const newChat = el("button", { type: "button", class: "ghost", title: "Start a new chat" }, ["New chat"]);
  const close = el("button", { type: "button", class: "icon", "aria-label": "Close chat", html: ICON_CLOSE });

  const panel = el("section", { class: "panel", role: "dialog", "aria-label": `${title} chat`, hidden: "" }, [
    el("header", {}, [
      el("img", { src: logoUrl, alt: "", class: "logo" }),
      el("strong", { class: "title" }, [title]),
      newChat,
      close,
    ]),
    log,
    chips,
    composer,
    el("p", { class: "fineprint" }, [notice, " ", el("a", { href: privacyUrl, target: "_blank", rel: "noopener" }, ["Privacy Policy"])]),
  ]);
  const launcher = el("button", { type: "button", class: "launcher", "aria-label": `Chat with ${title}`, "aria-expanded": "false", html: ICON_CHAT });

  root.append(el("style", {}, [css]), panel, launcher);

  let busy = false;
  let greetingMsg: HTMLElement | null = null; // the greeting, while it waits to be typed out on first open
  let finishTyping = () => {};

  /** Type a new assistant message out, once. Saved messages are shown as they are. */
  function type(msg: HTMLElement): void {
    finishTyping();
    log.setAttribute("aria-busy", "true"); // screen readers wait for the whole message
    finishTyping = typeOut(
      msg,
      () => (log.scrollTop = log.scrollHeight),
      () => log.removeAttribute("aria-busy"),
    );
  }

  function add(kind: Kind, text: string): HTMLElement {
    const msg = el("div", { class: `msg ${kind}` });
    if (kind === "bot") renderReply(msg, text);
    else renderInline(msg, text);
    log.append(msg);
    log.scrollTop = log.scrollHeight;
    return msg;
  }

  function typing(): HTMLElement {
    const dots = el("div", { class: "msg bot", "aria-label": "Assistant is typing" }, [el("span", { class: "typing" }, [el("span"), el("span"), el("span")])]);
    log.append(dots);
    log.scrollTop = log.scrollHeight;
    return dots;
  }

  // Shows the saved conversation if there is one (the visitor came from another page), else the greeting.
  function start(): void {
    finishTyping();
    log.replaceChildren();
    const first = add("bot", greeting);
    const saved = history ? history.messages(api.conversationId) : [];
    greetingMsg = saved.length || history?.greeted ? null : first;
    for (const m of saved) add(m.kind, m.text);
    chips.hidden = saved.length > 0;
  }

  function setOpen(open: boolean, focus = true): void {
    panel.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    launcher.innerHTML = open ? ICON_CLOSE : ICON_CHAT;
    launcher.setAttribute("aria-label", open ? "Close chat" : `Chat with ${title}`);
    if (history) history.open = open;
    if (open) log.scrollTop = log.scrollHeight;
    if (open && focus) input.focus();
    if (open && greetingMsg) {
      type(greetingMsg);
      greetingMsg = null;
      if (history) history.greeted = true;
    }
    if (!open) finishTyping();
  }

  function autosize(): void {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 110) + "px";
  }

  async function ask(text: string): Promise<void> {
    const message = text.trim();
    if (busy || !message) return;
    busy = true;
    send.disabled = true;
    chips.hidden = true;
    finishTyping();
    add("me", message);
    input.value = "";
    autosize();
    const dots = typing();
    try {
      const reply = await api.send(message);
      dots.remove();
      const msg = add("bot", reply);
      if (!panel.hidden) type(msg);
      // Saved only once the backend has replied: that is when the conversation id is known.
      history?.add(api.conversationId, "me", message);
      history?.add(api.conversationId, "bot", reply);
    } catch (err) {
      add("error", err instanceof ChatError ? err.message : "Something went wrong. Please try again.");
    } finally {
      dots.remove();
      busy = false;
      send.disabled = false;
      input.focus();
    }
  }

  launcher.addEventListener("click", () => setOpen(panel.hidden));
  close.addEventListener("click", () => {
    setOpen(false);
    launcher.focus();
  });
  root.addEventListener("keydown", (e) => {
    if ((e as KeyboardEvent).key === "Escape" && !panel.hidden) {
      setOpen(false);
      launcher.focus();
    }
  });
  composer.addEventListener("submit", (e) => {
    e.preventDefault();
    void ask(input.value);
  });
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void ask(input.value);
    }
  });
  chips.addEventListener("click", (e) => {
    const button = (e.target as HTMLElement).closest("button");
    if (button) void ask(button.textContent ?? "");
  });
  newChat.addEventListener("click", () => {
    api.reset();
    history?.clear();
    start();
    input.focus();
  });

  start();
  // Reopen after a page change, without grabbing focus. Not on phones, where the box covers the page.
  if (history?.open && window.matchMedia?.("(min-width: 481px)").matches) setOpen(true, false);
  return {
    open: () => setOpen(true),
    close: () => setOpen(false),
    ask: (text) => {
      setOpen(true);
      void ask(text);
    },
    host,
  };
}
