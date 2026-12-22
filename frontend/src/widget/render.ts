// Turns assistant text into safe DOM: plain text, clickable links, bullet lists
// and day headings. Never injects HTML from a reply.

const URL_RE = /(https?:\/\/[^\s)]+|(?:www\.)?(?:instagram|tiktok|facebook)\.com\/[^\s)]+)/g;
const HAS_URL = new RegExp(URL_RE.source);
const BULLET_RE = /^\s*(?:[•\-*]|\d+[.)])\s+/;

export function renderInline(el: HTMLElement, text: string): void {
  let last = 0;
  for (const m of text.matchAll(URL_RE)) {
    const start = m.index ?? 0;
    el.append(document.createTextNode(text.slice(last, start)));
    const url = m[0].replace(/[.,!?]+$/, "");
    const a = document.createElement("a");
    a.href = url.startsWith("http") ? url : "https://" + url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = url;
    el.append(a);
    last = start + url.length;
  }
  el.append(document.createTextNode(text.slice(last)));
}

export function renderReply(el: HTMLElement, text: string): void {
  // A short line directly above a bullet list (e.g. "Mon, Dec 21") becomes a heading.
  const lines = text.replace(/\*\*/g, "").split("\n");
  let list: HTMLUListElement | null = null;
  lines.forEach((raw, i) => {
    const line = raw.trimEnd();
    if (BULLET_RE.test(line)) {
      if (!list) {
        list = document.createElement("ul");
        el.append(list);
      }
      const li = document.createElement("li");
      renderInline(li, line.replace(BULLET_RE, ""));
      list.append(li);
      return;
    }
    list = null;
    if (!line.trim()) {
      el.append(Object.assign(document.createElement("div"), { className: "gap" }));
      return;
    }
    const next = (lines[i + 1] || "").trimEnd();
    const p = document.createElement("p");
    if (BULLET_RE.test(next) && line.length <= 40 && !HAS_URL.test(line)) p.className = "heading";
    renderInline(p, line);
    el.append(p);
  });
}
