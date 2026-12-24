import { renderReply } from "./render";
import { typeOut } from "./typeOut";

const REPLY = "This week:\n\nMon, Dec 28\n• 7:00 PM – Zumba\n• 8:15 PM – Hip Hop\n\nSee https://drift.example/classes.";

function rendered(): HTMLElement {
  const el = document.createElement("div");
  renderReply(el, REPLY);
  return el;
}

afterEach(() => vi.unstubAllGlobals());

test("starts empty, and finishing early shows exactly the full message", () => {
  const el = rendered();
  const done = vi.fn();
  const finish = typeOut(el, undefined, done);
  expect(el.textContent).toBe("");
  expect([...el.querySelectorAll<HTMLElement>("li")].every((li) => li.hidden)).toBe(true);
  finish();
  finish();

  expect(el.innerHTML).toBe(rendered().innerHTML);
  expect(done).toHaveBeenCalledTimes(1);
});

test("types to the end by itself", async () => {
  const el = rendered();
  await new Promise<void>((resolve) => typeOut(el, undefined, resolve));
  expect(el.innerHTML).toBe(rendered().innerHTML);
});

test("visitors who ask for less motion get the whole message at once", () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const el = rendered();
  typeOut(el);
  expect(el.innerHTML).toBe(rendered().innerHTML);
});
