import { mockApi } from "../test/fetch";
import { ChatApi } from "./api";
import { ChatHistory } from "./history";
import { mountWidget } from "./panel";

function mount() {
  const widget = mountWidget({
    api: new ChatApi(""),
    history: new ChatHistory(),
    css: "",
    logoUrl: "/brand/drift-mark.png",
    title: "Drift Studio",
    subtitle: "Classes",
    greeting: "Hi! Ask me anything.",
    suggestions: ["Classes this week"],
    notice: "Nothing here is a real booking.",
    privacyUrl: "/privacy",
  });
  return { widget, root: widget.host.shadowRoot! };
}

afterEach(() => {
  document.body.replaceChildren();
});

test("opens on the launcher with the greeting and the notice", () => {
  const { root } = mount();
  const panel = root.querySelector<HTMLElement>(".panel")!;
  expect(panel.hidden).toBe(true);
  root.querySelector<HTMLButtonElement>(".launcher")!.click();
  expect(panel.hidden).toBe(false);
  expect(root.querySelector(".msg.bot")!.textContent).toBe("Hi! Ask me anything.");
  expect(root.querySelector(".fineprint")!.textContent).toBe("Nothing here is a real booking. Privacy Policy");
  expect(root.querySelector(".fineprint a")!.getAttribute("href")).toBe("/privacy");
});

test("ask() sends the question, shows the reply and saves both", async () => {
  mockApi({ "POST /chat": { body: { conversation_id: "c1", reply: "Zumba is at 7:00 PM." } } });
  const { widget, root } = mount();
  widget.ask("When is Zumba?");
  await vi.waitFor(() => expect(root.querySelectorAll(".msg.bot")[1]?.textContent).toBe("Zumba is at 7:00 PM."));
  expect(root.querySelector(".msg.me")!.textContent).toBe("When is Zumba?");
  expect(root.querySelector(".typing")).toBeNull();
  expect(new ChatHistory().messages("c1")).toHaveLength(2);
});

test("errors show in the log and New chat starts over", async () => {
  mockApi({ "POST /chat": { status: 503, body: { detail: "Try again later." } } });
  const { widget, root } = mount();
  widget.ask("hello");
  await vi.waitFor(() => expect(root.querySelector(".msg.error")?.textContent).toBe("Try again later."));
  root.querySelector<HTMLButtonElement>("button.ghost")!.click();
  expect(root.querySelectorAll(".msg")).toHaveLength(1);
});
