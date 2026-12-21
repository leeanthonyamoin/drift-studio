(() => {
  const log = document.getElementById("log");
  const form = document.getElementById("composer");
  const input = document.getElementById("input");
  const send = document.getElementById("send");
  const chips = document.getElementById("chips");
  const KEY = "studio-assistant-conversation";
  let conversationId = localStorage.getItem(KEY);
  let busy = false;

  const URL_RE = /(https?:\/\/[^\s)]+|(?:www\.)?(?:instagram|tiktok|facebook)\.com\/[^\s)]+)/g;

  const BULLET_RE = /^\s*(?:[•\-*]|\d+[.)])\s+/;
  const HAS_URL = new RegExp(URL_RE.source);

  function renderInline(el, text) {
    // Plain text with safe links: never inject HTML from the reply.
    let last = 0;
    for (const m of text.matchAll(URL_RE)) {
      el.append(document.createTextNode(text.slice(last, m.index)));
      let url = m[0].replace(/[.,!?]+$/, "");
      const a = document.createElement("a");
      a.href = url.startsWith("http") ? url : "https://" + url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = url;
      el.append(a);
      last = m.index + url.length;
    }
    el.append(document.createTextNode(text.slice(last)));
  }

  function render(el, text) {
    // Lines become blocks: bullets get a hanging indent, and a short line
    // directly above a bullet list (e.g. "Mon, Dec 21") is shown as a heading.
    const lines = text.replace(/\*\*/g, "").split("\n");
    let list = null;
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
      const isHeading = BULLET_RE.test(next) && line.length <= 40 && !HAS_URL.test(line);
      const p = document.createElement("p");
      if (isHeading) p.className = "heading";
      renderInline(p, line);
      el.append(p);
    });
  }

  function add(kind, text) {
    const el = document.createElement("div");
    el.className = "msg " + kind;
    if (kind === "bot") render(el, text);
    else renderInline(el, text);
    log.append(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  function typing() {
    const el = document.createElement("div");
    el.className = "msg bot";
    el.innerHTML = '<span class="typing" aria-label="Assistant is typing"><span></span><span></span><span></span></span>';
    log.append(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }

  async function ask(text) {
    if (busy || !text.trim()) return;
    busy = true;
    send.disabled = true;
    chips.hidden = true;
    add("me", text);
    input.value = "";
    autosize();
    const dots = typing();
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, conversation_id: conversationId }),
      });
      const data = await res.json().catch(() => ({}));
      dots.remove();
      if (!res.ok) {
        add("error", typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.");
        return;
      }
      conversationId = data.conversation_id;
      localStorage.setItem(KEY, conversationId);
      add("bot", data.reply);
    } catch {
      dots.remove();
      add("error", "Can't reach the assistant. Check your connection and try again.");
    } finally {
      busy = false;
      send.disabled = false;
      input.focus();
    }
  }

  function autosize() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    ask(input.value);
  });
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      ask(input.value);
    }
  });
  chips.addEventListener("click", (e) => {
    if (e.target instanceof HTMLButtonElement) ask(e.target.textContent);
  });
  document.getElementById("new-chat").addEventListener("click", () => {
    conversationId = null;
    localStorage.removeItem(KEY);
    log.querySelectorAll(".msg:not(:first-child)").forEach((n) => n.remove());
    chips.hidden = false;
    input.focus();
  });
})();
