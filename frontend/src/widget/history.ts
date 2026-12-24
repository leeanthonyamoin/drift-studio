// Remembers what the chat box showed, so moving to another page of the site doesn't wipe it.
// The backend keeps the conversation itself (api.ts stores its id); this keeps the
// visible messages and whether the box was open. No DOM here.

export type Kind = "me" | "bot" | "error";
export type Shown = { kind: Kind; text: string };

const MAX_MESSAGES = 60;

function read<T>(storage: Storage, key: string, fallback: T): T {
  try {
    const raw = storage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback; // storage blocked or bad JSON: start fresh
  }
}

function write(storage: Storage, key: string, value: unknown): void {
  try {
    if (value === null) storage.removeItem(key);
    else storage.setItem(key, JSON.stringify(value));
  } catch {
    /* keep working without persistence */
  }
}

export class ChatHistory {
  private storage: Storage;
  private session: Storage;
  private key: string;

  constructor({ storage = window.localStorage, session = window.sessionStorage, key = "drift-chat-history" } = {}) {
    this.storage = storage; // messages: kept with the conversation id, across visits
    this.session = session; // open/closed: only for this tab, so a new visit starts closed
    this.key = key;
  }

  /** The messages for this conversation, or [] if the saved ones belong to another. */
  messages(conversationId: string | null): Shown[] {
    const saved = read<{ conversationId: string; messages: Shown[] } | null>(this.storage, this.key, null);
    return saved && conversationId && saved.conversationId === conversationId ? saved.messages : [];
  }

  add(conversationId: string | null, kind: Kind, text: string): void {
    if (!conversationId) return;
    const messages = [...this.messages(conversationId), { kind, text }].slice(-MAX_MESSAGES);
    write(this.storage, this.key, { conversationId, messages });
  }

  clear(): void {
    write(this.storage, this.key, null);
  }

  /** Whether the greeting has been typed out in this tab. */
  get greeted(): boolean {
    return read<boolean>(this.session, `${this.key}-greeted`, false) === true;
  }

  set greeted(value: boolean) {
    write(this.session, `${this.key}-greeted`, value ? true : null);
  }

  get open(): boolean {
    return read<boolean>(this.session, `${this.key}-open`, false) === true;
  }

  set open(value: boolean) {
    write(this.session, `${this.key}-open`, value ? true : null);
  }
}
