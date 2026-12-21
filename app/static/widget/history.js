// Remembers what the chat box showed, so moving to another page of the site doesn't wipe it.
// The server already keeps the conversation itself (api.js stores its id); this keeps the
// visible messages and whether the box was open. No DOM here.

const MAX_MESSAGES = 60;

function read(storage, key, fallback) {
  try {
    const raw = storage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback; // storage blocked or bad JSON: start fresh
  }
}

function write(storage, key, value) {
  try {
    if (value === null) storage.removeItem(key);
    else storage.setItem(key, JSON.stringify(value));
  } catch {
    /* keep working without persistence */
  }
}

export class ChatHistory {
  constructor({ storage = window.localStorage, session = window.sessionStorage, key = "drift-chat-history" } = {}) {
    this.storage = storage; // messages: kept with the conversation id, across visits
    this.session = session; // open/closed: only for this tab, so a new visit starts closed
    this.key = key;
  }

  /** [{kind: "me" | "bot" | "error", text}] for this conversation, or [] if it doesn't match. */
  messages(conversationId) {
    const saved = read(this.storage, this.key, null);
    return saved && conversationId && saved.conversationId === conversationId ? saved.messages : [];
  }

  add(conversationId, kind, text) {
    if (!conversationId) return;
    const messages = [...this.messages(conversationId), { kind, text }].slice(-MAX_MESSAGES);
    write(this.storage, this.key, { conversationId, messages });
  }

  clear() {
    write(this.storage, this.key, null);
  }

  get open() {
    return read(this.session, `${this.key}-open`, false) === true;
  }

  set open(value) {
    write(this.session, `${this.key}-open`, value ? true : null);
  }
}
