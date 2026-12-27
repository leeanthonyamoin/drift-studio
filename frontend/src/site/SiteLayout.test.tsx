import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";

import { ownerReturn } from "../lib/ownerReturn";
import { mockApi } from "../test/fetch";
import { AppRoutes } from "../App";
import { SiteLayout } from "./SiteLayout";

function scrollTo(y: number) {
  Object.defineProperty(window, "scrollY", { value: y, configurable: true });
  fireEvent.scroll(window);
}

function renderAt(path: string) {
  mockApi({ "GET /public/contact": { status: 500, body: {} } });
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<SiteLayout />}>
          <Route path="*" element={<main id="main" />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
  return screen.getByRole("banner");
}

afterEach(() => scrollTo(0));

test("on the home page the header is clear at the top and solid once scrolled", () => {
  const header = renderAt("/");
  expect(header).toHaveClass("over-hero", "is-clear");
  scrollTo(200);
  expect(header).toHaveClass("over-hero");
  expect(header).not.toHaveClass("is-clear");
  scrollTo(0);
  expect(header).toHaveClass("is-clear");
});

test.each(["/", "/classes"])("%s says the studio is closed and the site is a portfolio", (path) => {
  renderAt(path);
  expect(screen.getByRole("complementary", { name: "Studio notice" })).toHaveTextContent("Drift Studio is now closed. This website is for portfolio purposes only.");
});

test("the site never links to the owner login", () => {
  renderAt("/");
  expect(screen.queryByRole("link", { name: /owner|edit/i })).toBeNull();
});

test("an owner who came from an owner screen gets a button back to it", async () => {
  ownerReturn.set("/owner/bookings");
  mockApi({ "GET /auth/me": { body: { username: "admin" } }, "GET /public/contact": { status: 500, body: {} } });
  render(<MemoryRouter><SiteLayout /></MemoryRouter>);
  expect(await screen.findByRole("link", { name: "Back to owner" })).toHaveAttribute("href", "/owner/bookings");
});

test("no button once logged out, and none for an owner who didn't come from an owner screen", async () => {
  ownerReturn.set("/owner");
  const loggedOut = mockApi({ "GET /auth/me": { status: 401, body: {} }, "GET /public/contact": { status: 500, body: {} } });
  const { unmount } = render(<MemoryRouter><SiteLayout /></MemoryRouter>);
  await vi.waitFor(() => expect(loggedOut.mock.calls.some(([url]) => url === "/api/v1/auth/me")).toBe(true));
  expect(screen.queryByRole("link", { name: "Back to owner" })).toBeNull();
  unmount();

  ownerReturn.clear();
  const fetch = mockApi({ "GET /auth/me": { body: { username: "admin" } }, "GET /public/contact": { status: 500, body: {} } });
  render(<MemoryRouter><SiteLayout /></MemoryRouter>);
  expect(fetch.mock.calls.some(([url]) => url === "/api/v1/auth/me")).toBe(false);
});

test("About is a page of its own, and the menu marks it instead of Home", () => {
  mockApi({ "GET /public/contact": { status: 500, body: {} } });
  render(<MemoryRouter initialEntries={["/about"]}><AppRoutes /></MemoryRouter>);
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("About");
  const menu = within(screen.getByRole("navigation", { name: "Studio pages" }));
  expect(menu.getByRole("link", { name: "About" })).toHaveAttribute("aria-current", "page");
  expect(menu.getByRole("link", { name: "Home" })).not.toHaveAttribute("aria-current");
});

test("the menu button opens the links, and a link, Escape or a press outside closes them", () => {
  const header = renderAt("/");
  const button = within(header).getByRole("button", { name: "Open menu" });
  const isOpen = () => button.getAttribute("aria-expanded") === "true";
  expect(isOpen()).toBe(false);

  fireEvent.click(button);
  expect(isOpen()).toBe(true);
  expect(button).toHaveAccessibleName("Close menu");
  expect(header).toHaveClass("is-open");
  expect(header).not.toHaveClass("is-clear");
  fireEvent.keyDown(document, { key: "Escape" });
  expect(isOpen()).toBe(false);
  expect(button).toHaveFocus();

  fireEvent.click(button);
  fireEvent.pointerDown(document.body);
  expect(isOpen()).toBe(false);

  fireEvent.click(button);
  fireEvent.click(within(header).getByRole("link", { name: "Classes" }));
  expect(isOpen()).toBe(false);
});

test("pages without a photo behind the header keep it solid", () => {
  expect(renderAt("/classes")).not.toHaveClass("is-clear");
});

test.each([
  ["/privacy", "Privacy Policy", "What the site collects"],
  ["/terms", "Terms & Conditions", "Bookings are not real"],
])("%s has its own page, linked from the footer but not the menu", (path, title, section) => {
  mockApi({ "GET /public/contact": { status: 500, body: {} } });
  render(<MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>);
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(title);
  expect(screen.getByRole("heading", { name: section })).toBeInTheDocument();
  expect(document.title).toBe(`${title} · Drift Studio`);
  expect(within(screen.getByRole("contentinfo")).getByRole("link", { name: title })).toHaveAttribute("href", path);
  expect(within(screen.getByRole("navigation", { name: "Studio pages" })).queryByRole("link", { name: title })).toBeNull();
});
