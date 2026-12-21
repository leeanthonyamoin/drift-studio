import { renderInline, renderReply } from "./render";

function reply(text: string): HTMLElement {
  const el = document.createElement("div");
  renderReply(el, text);
  return el;
}

test("links become safe anchors and trailing punctuation stays text", () => {
  const el = document.createElement("p");
  renderInline(el, "Book at https://drift.example/book. Or instagram.com/driftstudioph!");
  const links = [...el.querySelectorAll("a")];
  expect(links.map((a) => a.href)).toEqual(["https://drift.example/book", "https://instagram.com/driftstudioph"]);
  expect(links.every((a) => a.target === "_blank" && a.rel === "noopener noreferrer")).toBe(true);
  expect(el.textContent).toBe("Book at https://drift.example/book. Or instagram.com/driftstudioph!");
});

test("bullets become a list and the short line above becomes a heading", () => {
  const el = reply("Classes this week.\n\nWed, Dec 23\n• 7:00 PM – Zumba with MAVI\n• 8:30 PM – Jazz Funk with TRISH");
  expect(el.querySelector("p.heading")?.textContent).toBe("Wed, Dec 23");
  expect([...el.querySelectorAll("li")].map((li) => li.textContent)).toEqual(["7:00 PM – Zumba with MAVI", "8:30 PM – Jazz Funk with TRISH"]);
  expect(el.querySelector(".gap")).not.toBeNull();
});

test("HTML in a reply is shown as text, never parsed", () => {
  const el = reply('<img src=x onerror="alert(1)"> **bold**');
  expect(el.querySelector("img")).toBeNull();
  expect(el.textContent).toBe('<img src=x onerror="alert(1)"> bold');
});
