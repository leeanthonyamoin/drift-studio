import { ChatHistory } from "./history";

test("keeps messages per conversation and forgets them for another", () => {
  const h = new ChatHistory();
  h.add("c1", "me", "hi");
  h.add("c1", "bot", "hello");
  expect(h.messages("c1")).toEqual([{ kind: "me", text: "hi" }, { kind: "bot", text: "hello" }]);
  expect(h.messages("c2")).toEqual([]);
  h.add(null, "me", "lost"); // no conversation id yet: nothing saved
  expect(h.messages("c1")).toHaveLength(2);
  h.clear();
  expect(h.messages("c1")).toEqual([]);
});

test("caps saved messages and remembers open state for the tab only", () => {
  const h = new ChatHistory();
  for (let i = 0; i < 70; i++) h.add("c1", "me", String(i));
  expect(h.messages("c1")).toHaveLength(60);
  expect(h.messages("c1")[0].text).toBe("10");
  expect(h.open).toBe(false);
  h.open = true;
  expect(sessionStorage.getItem("drift-chat-history-open")).toBe("true");
});

test("bad saved JSON starts fresh", () => {
  localStorage.setItem("drift-chat-history", "{not json");
  expect(new ChatHistory().messages("c1")).toEqual([]);
});
