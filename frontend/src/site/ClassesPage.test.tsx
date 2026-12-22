import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import type { Schedule, ScheduleClass } from "../api";
import { mockApi } from "../test/fetch";
import { ClassesPage } from "./ClassesPage";

function cls(id: number, date: string, style: string, coach: string): ScheduleClass {
  return {
    id, starts_at: `${date}T19:00:00`, time: "7:00 PM", coaches: [coach], style, level: null, piece: null,
    price_php: 350, register_url: null, ask: `Is there a slot left in ${style} with ${coach}?`,
  };
}

const day = (date: string, classes: ScheduleClass[], today = false) => ({ date, today, classes });

const SCHEDULE: Schedule = {
  weeks: [
    { id: "w0", name: "This week", range: "Dec 21 to Dec 27", count: 2, days: [day("2026-12-21", [], true), day("2026-12-23", [cls(1, "2026-12-23", "Zumba", "Mavi"), cls(2, "2026-12-23", "Jazz funk", "Trish")])] },
    { id: "w1", name: "Next week", range: "Dec 28 to Jan 3", count: 1, days: [day("2026-12-30", [cls(3, "2026-12-30", "House", "Joaquin")])] },
  ],
  styles: ["House", "Jazz funk", "Zumba"],
  coaches: ["Joaquin", "Mavi", "Trish"],
  count: 3,
};

const agenda = () => within(screen.getByRole("tabpanel"));

function show() {
  mockApi({ "GET /public/classes": { body: SCHEDULE } });
  render(<MemoryRouter><ClassesPage /></MemoryRouter>);
}

test("shows this week first, with empty days marked", async () => {
  show();
  await screen.findByRole("tabpanel");
  expect(agenda().getByText("Zumba")).toBeInTheDocument();
  expect(agenda().getByText("Jazz funk")).toBeInTheDocument();
  expect(agenda().queryByText("House")).toBeNull();
  expect(screen.getByRole("tab", { name: /This week/ })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByText("Today")).toBeInTheDocument();
});

test("style filter hides other classes and points to the week that has a match", async () => {
  show();
  const user = userEvent.setup();
  await screen.findByRole("tabpanel");
  await user.click(screen.getByRole("button", { name: "House" }));
  expect(agenda().queryByText("Zumba")).toBeNull();
  await user.click(screen.getByRole("button", { name: "See 1 in next week" }));
  expect(screen.getByRole("tab", { name: /Next week/ })).toHaveAttribute("aria-selected", "true");
  expect(agenda().getByText("House")).toBeInTheDocument();
});

test("coach filter and the ask button", async () => {
  show();
  const user = userEvent.setup();
  const ask = vi.fn();
  window.driftChat = { ask, open: vi.fn(), close: vi.fn(), host: document.createElement("div") };
  await screen.findByRole("tabpanel");
  await user.selectOptions(screen.getByRole("combobox"), "trish");
  expect(agenda().queryByText("Zumba")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Ask about Jazz funk at 7:00 PM" }));
  expect(ask).toHaveBeenCalledWith("Is there a slot left in Jazz funk with Trish?");
  delete window.driftChat;
});

test("a failed load says so", async () => {
  mockApi({ "GET /public/classes": { status: 503, body: { detail: "Database is down." } } });
  render(<MemoryRouter><ClassesPage /></MemoryRouter>);
  expect(await screen.findByRole("alert")).toHaveTextContent("Database is down.");
});
