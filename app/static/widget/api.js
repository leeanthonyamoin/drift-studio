// Talks to POST /api/chat and remembers the visitor's conversation id. No DOM here.

export class ChatError extends Error {}

export class ChatApi {
  constructor(baseUrl, { storage = window.localStorage, key = "drift-chat-conversation" } = {}) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.storage = storage;
    this.key = key;
  }

  get conversationId() {
    try {
      return this.storage.getItem(this.key);
    } catch {
      return null; // storage blocked (private mode, third-party iframe)
    }
  }

  set conversationId(id) {
    try {
      if (id) this.storage.setItem(this.key, id);
      else this.storage.removeItem(this.key);
    } catch {
      /* keep working without persistence */
    }
  }

  reset() {
    this.conversationId = null;
  }

  async send(message) {
    let res;
    try {
      res = await fetch(`${this.baseUrl}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, conversation_id: this.conversationId }),
      });
    } catch {
      throw new ChatError("Can't reach the assistant. Check your connection and try again.");
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ChatError(typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.");
    }
    this.conversationId = data.conversation_id;
    return data.reply;
  }
}
