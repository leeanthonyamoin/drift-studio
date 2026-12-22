import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import { AppRoutes } from "../App";
import { mockApi } from "../test/fetch";

const ME = { "GET /auth/me": { body: { username: "admin" } } };
const COACHES = [
  { id: 1, name: "MAVI", styles: "Zumba", contact: null, bio: null, upcoming_classes: 1 },
  { id: 2, name: "KAI", styles: null, contact: null, bio: null, upcoming_classes: 0 },
];
const CLASS = {
  id: 7, coaches: ["MAVI"], coach_raw: "MAVI", style: "ZUMBA", piece: null, starts_at: "2026-12-23T19:00:00",
  price_php: 200, capacity: 30, booked: 4, added_by_owner: false,
};
const ROOM = { id: "dance-hall", name: "Dance Hall", space_ids: ["dance-hall", "dance-hall-workshop"] };

const show = (path: string) => render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>);
const sent = (fetch: ReturnType<typeof mockApi>, method: string, path: string) =>
  fetch.mock.calls.filter(([url, init]) => url === `/api/v1${path}` && init?.method === method).map(([, init]) => JSON.parse(String(init?.body)));

test("classes is a list; adding one opens a pop-up with the coach profiles to pick from", async () => {
  const fetch = mockApi({ ...ME, "GET /owner/classes": { body: [CLASS] }, "GET /owner/coaches": { body: COACHES }, "POST /owner/classes": { status: 201, body: CLASS } });
  show("/owner/classes");
  const user = userEvent.setup();
  expect(await screen.findByText("4 / 30")).toBeInTheDocument();
  expect(screen.queryByLabelText("Style and level")).toBeNull();

  await user.click(screen.getByRole("button", { name: "Add class" }));
  const form = within(screen.getByRole("dialog", { name: "Add a class" }));
  await user.selectOptions(form.getByLabelText("Coach"), "KAI");
  await user.type(form.getByLabelText("Style and level"), "HOUSE");
  await user.type(form.getByLabelText("Date"), "2026-12-30");
  await user.type(form.getByLabelText("Start time"), "19:00");
  await user.type(form.getByLabelText("Price (₱)"), "350");
  await user.click(form.getByRole("button", { name: "Add class" }));

  expect(await screen.findByText("Added HOUSE.")).toBeInTheDocument();
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(sent(fetch, "POST", "/owner/classes")[0]).toMatchObject({ coach_ids: [2], style: "HOUSE", capacity: "20" });
});

test("a refused save keeps the pop-up open and says why", async () => {
  mockApi({ ...ME, "GET /owner/classes": { body: [CLASS] }, "GET /owner/coaches": { body: COACHES }, "PUT /owner/classes/7": { status: 422, body: { detail: "4 spots are already booked." } } });
  show("/owner/classes");
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Edit" }));
  const dialog = within(screen.getByRole("dialog", { name: "Edit class" }));
  expect(dialog.getByLabelText("Coach")).toHaveDisplayValue("MAVI");
  await user.click(dialog.getByRole("button", { name: "Save class" }));
  expect(await dialog.findByRole("alert")).toHaveTextContent("4 spots are already booked.");
  expect(dialog.getByLabelText("Style and level")).toHaveValue("ZUMBA");
});

test("bookings: the Add booking pop-up follows the tab, and a room is listed once", async () => {
  mockApi({
    ...ME, "GET /owner/classes": { body: [CLASS] }, "GET /owner/class-bookings": { body: [] },
    "GET /owner/bookings": { body: { bookings: [], spaces: [ROOM] } }, "GET /owner/leads?kind=rental_inquiry": { body: { leads: [], statuses: [] } },
  });
  show("/owner/bookings");
  const user = userEvent.setup();
  const add = await screen.findByRole("button", { name: "Add booking" });
  await vi.waitFor(() => expect(add).toBeEnabled());
  await user.click(add);
  expect(within(screen.getByRole("dialog", { name: "Add a class booking" })).getByRole("option", { name: /ZUMBA.*26 left/ })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Cancel" }));

  await user.click(screen.getByRole("button", { name: /Studio rentals/ }));
  await user.click(screen.getByRole("button", { name: "Add booking" }));
  expect(within(screen.getByRole("dialog", { name: "Add a studio rental" })).getAllByRole("option", { name: "Dance Hall" })).toHaveLength(1);
});

test("studio shows one section at a time and keeps unsaved edits; a room has one form with a rate per use", async () => {
  const section = (key: string, title: string) => ({ key, title, fields: [{ key: `${key}.name`, label: `${title} name`, text: "old", is_json: false }] });
  const room = {
    id: "dance-hall", name: "Dance Hall", size_sqm: 120, capacity_pax: 30, capacity_is_max: true,
    rates: [{ space_id: "dance-hall", use: "Rehearsals", rate_php_per_hour: 649 }, { space_id: "dance-hall-workshop", use: "Workshops", rate_php_per_hour: 999 }],
  };
  const venue = { id: "v", name: "Drift Studio", address: null, open_time: null, close_time: null, days: null, min_booking_hours: null, min_notice_hours: null, booking_url: null, unknown: [], rooms: [room] };
  const fetch = mockApi({ ...ME, "GET /owner/studio": { body: { sections: [section("studio", "About the studio"), section("contact", "Contact")], venues: [venue] } }, "PUT /owner/studio/rooms/dance-hall": { body: room } });
  show("/owner/studio");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("About the studio name"), "!");
  expect(screen.getByLabelText("Contact name")).not.toBeVisible();

  const nav = within(screen.getByRole("navigation", { name: "Studio settings" }));
  expect(nav.getAllByRole("button", { name: "Dance Hall" })).toHaveLength(1);
  await user.click(nav.getByRole("button", { name: "Dance Hall" }));
  expect(screen.getByLabelText("About the studio name")).not.toBeVisible();
  await user.clear(screen.getByLabelText("Workshops"));
  await user.type(screen.getByLabelText("Workshops"), "1100");
  await user.click(screen.getByRole("button", { name: "Save room" }));
  expect(await screen.findByText("Dance Hall saved.")).toBeInTheDocument();
  expect(sent(fetch, "PUT", "/owner/studio/rooms/dance-hall")[0]).toMatchObject({ capacity_pax: "30", rates: { "dance-hall": "649", "dance-hall-workshop": "1100" } });

  await user.click(nav.getByRole("button", { name: "About the studio" }));
  expect(screen.getByLabelText("About the studio name")).toHaveValue("old!");
});
