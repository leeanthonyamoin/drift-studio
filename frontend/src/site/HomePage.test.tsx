import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";

import { mockApi } from "../test/fetch";
import { ContactPage } from "./ContactPage";
import { HomePage } from "./HomePage";
import { SiteFooter } from "./SiteFooter";

const HOME = {
  name: "Drift Studio",
  tagline: "To move with style, to dance in your own rhythm.",
  description: "A place to grow skills.",
  offerings: ["Dance classes", "Zumba"],
  announcements: [{ id: 1, message: "Holiday hours on Dec 24.", starts_on: "2026-12-20", ends_on: null }],
};

const CONTACT = {
  address: "Taytay, Rizal",
  floor: "2nd floor",
  map_search: null,
  map_url: "https://maps.example/drift",
  waze_url: "https://waze.example/drift",
  landmarks: null,
  commute: null,
  parking: "Free parking.",
  hours: "8:00 AM to 10:00 PM",
  phone: "0900 123 4567",
  email: "driftstudioph@gmail.com",
  social: { facebook: "https://facebook.com/driftstudioph", tiktok: "https://tiktok.com/@driftstudioph" },
  handle: "@driftstudioph",
  website: null,
  unknown: [],
};

test("hero is just the wordmark and two round buttons: Classes and Rental", async () => {
  mockApi({ "GET /public/home": { body: HOME } });
  render(<MemoryRouter><HomePage /></MemoryRouter>);
  const hero = screen.getByRole("region", { name: "Drift Studio" });
  const buttons = within(screen.getByRole("navigation", { name: "Start here" })).getAllByRole("link");
  expect(buttons.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Classes", "/classes"], ["Rental", "/rental"]]);
  await screen.findByText(HOME.tagline);
  expect(within(hero).queryByText(HOME.tagline)).toBeNull(); // the tagline lives in its own section now
});

test("the statement section has the tagline and the offerings; the photo links to the rental page", async () => {
  mockApi({ "GET /public/home": { body: HOME } });
  render(<MemoryRouter><HomePage /></MemoryRouter>);
  const statement = screen.getByRole("region", { name: "What we do" });
  expect(await within(statement).findByText(HOME.tagline)).toBeInTheDocument();
  const offers = within(statement).getByRole("list", { name: "What the studio offers" });
  expect(within(offers).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["01Dance classes", "02Zumba"]);
  expect(screen.getByRole("img", { name: /dance hall in the evening/ })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /See rental rates/ })).toHaveAttribute("href", "/rental");
  expect(screen.getByRole("status")).toHaveTextContent("Holiday hours on Dec 24.");
});

test("the hero's arrow glides down, and the About section leads to the About page", async () => {
  mockApi({ "GET /public/home": { body: HOME } });
  const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
  render(<MemoryRouter><HomePage /></MemoryRouter>);
  const about = screen.getByRole("region", { name: "About Drift Studio" });
  expect(await within(about).findByText("A place to grow skills.")).toBeInTheDocument();
  expect(within(about).getByRole("link", { name: "Read our story" })).toHaveAttribute("href", "/about");

  await userEvent.click(screen.getByRole("link", { name: "Scroll down" }));
  expect(scroll).toHaveBeenLastCalledWith({ behavior: "smooth" });
  expect(scroll.mock.contexts[0]).toBe(screen.getByRole("region", { name: "What we do" }));
  scroll.mockRestore();
});

test("contact has Google Maps and Waze links, and the socials as icons", async () => {
  mockApi({ "GET /public/contact": { body: CONTACT } });
  render(<MemoryRouter><ContactPage /></MemoryRouter>);
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/^Contact$/);
  expect(await screen.findByRole("link", { name: "Google Maps" })).toHaveAttribute("href", CONTACT.map_url);
  expect(screen.getByRole("link", { name: "Waze" })).toHaveAttribute("href", CONTACT.waze_url);
  expect(screen.getByText("Parking").nextSibling).toHaveTextContent("Free parking.");
  expect(screen.queryByText("Landmark")).toBeNull(); // nothing to say, so no row
  const tiktok = screen.getByRole("link", { name: "TikTok" });
  expect(tiktok).toHaveTextContent(/^$/);
  expect(tiktok.querySelector("svg")).not.toBeNull();
});

test("footer lists every page, the studio's contacts and the demo line", async () => {
  mockApi({ "GET /public/contact": { body: CONTACT } });
  render(<MemoryRouter><SiteFooter /></MemoryRouter>);
  const nav = screen.getByRole("navigation", { name: "Footer" });
  expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual(["Home", "About", "Classes", "Studio rental", "Contact", "FAQs"]);
  expect(await screen.findByRole("link", { name: "driftstudioph@gmail.com" })).toHaveAttribute("href", "mailto:driftstudioph@gmail.com");
  expect(screen.getByRole("link", { name: "0900 123 4567" })).toHaveAttribute("href", "tel:09001234567");
  expect(screen.getAllByRole("link", { name: "TikTok" })).toHaveLength(2); // text link and icon
  expect(screen.getByText("Taytay, Rizal")).toBeInTheDocument();
  expect(screen.getByText(/Nothing here is a real booking/)).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: /owner/i })).toBeNull(); // reached by its address only: /owner_login
});
