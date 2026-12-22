import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";

import { mockApi } from "../test/fetch";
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

test("the site never links to the owner login", () => {
  renderAt("/");
  expect(screen.queryByRole("link", { name: /owner|edit/i })).toBeNull();
});

test("pages without a photo behind the header keep it solid", () => {
  expect(renderAt("/classes")).not.toHaveClass("is-clear");
});
