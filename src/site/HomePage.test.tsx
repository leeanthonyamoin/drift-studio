import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";

import { mockApi } from "../test/fetch";
import { HomePage } from "./HomePage";
import { SiteFooter } from "./SiteFooter";

const HOME = {
  name: "Drift Studio",
  tagline: "To move with style, to dance in your own rhythm.",
  offerings: ["Dance classes", "Zumba"],
  announcements: [{ id: 1, message: "Holiday hours on Dec 24.", starts_on: "2026-12-20", ends_on: null }],
};

const CONTACT = {
  address: "Taytay, Rizal",
  floor: "2nd floor",
  map_search: null,
  map_url: null,
  phone: "0900 123 4567",
  email: "driftstudioph@gmail.com",
  social: { facebook: "https://facebook.com/driftstudioph", tiktok: "https://tiktok.com/@driftstudioph" },
  handle: "@driftstudioph",
  website: null,
  unknown: [],
};

test("hero shows the tagline and offerings; only Classes and Studio rental are buttons", async () => {
  mockApi({ "GET /public/home": { body: HOME } });
  render(<MemoryRouter><HomePage /></MemoryRouter>);
  expect(await screen.findByText(HOME.tagline)).toBeInTheDocument();
  const offers = screen.getByRole("list", { name: "What the studio offers" });
  expect(within(offers).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Dance classes", "Zumba"]);
  const tiles = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
  expect(tiles).toEqual(["/classes", "/rental"]);
  expect(screen.getByRole("status")).toHaveTextContent("Holiday hours on Dec 24.");
});

test("footer lists every page, the studio's contacts and the demo line", async () => {
  mockApi({ "GET /public/contact": { body: CONTACT } });
  render(<MemoryRouter><SiteFooter /></MemoryRouter>);
  const nav = screen.getByRole("navigation", { name: "Footer" });
  expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual(["Home", "Classes", "Studio rental", "Contact and location", "FAQs"]);
  expect(await screen.findByRole("link", { name: "driftstudioph@gmail.com" })).toHaveAttribute("href", "mailto:driftstudioph@gmail.com");
  expect(screen.getByRole("link", { name: "0900 123 4567" })).toHaveAttribute("href", "tel:09001234567");
  expect(screen.getAllByRole("link", { name: "TikTok" })).toHaveLength(2); // text link and icon
  expect(screen.getByText("Taytay, Rizal")).toBeInTheDocument();
  expect(screen.getByText(/Nothing here is a real booking/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Owner login" })).toHaveAttribute("href", "/owner");
});
