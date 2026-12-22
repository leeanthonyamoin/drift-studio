import { mockApi } from "../test/fetch";
import { ChatApi, ChatError } from "./api";

test("sends the message with the saved conversation id and stores the new one", async () => {
  const fetch = mockApi({ "POST /chat": { body: { conversation_id: "c2", reply: "Hi!" } } });
  const api = new ChatApi("https://backend.example/");
  api.conversationId = "c1";
  expect(await api.send("hello")).toBe("Hi!");
  const [url, init] = fetch.mock.calls[0];
  expect(String(url)).toBe("https://backend.example/api/v1/chat");
  expect(JSON.parse(String(init?.body))).toEqual({ message: "hello", conversation_id: "c1" });
  expect(api.conversationId).toBe("c2");
});

test("server messages are shown; network failures get a friendly one", async () => {
  mockApi({ "POST /chat": { status: 429, body: { detail: "Too many messages." } } });
  await expect(new ChatApi("").send("hi")).rejects.toThrow(new ChatError("Too many messages."));
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  await expect(new ChatApi("").send("hi")).rejects.toThrow(/Can't reach the assistant/);
});
