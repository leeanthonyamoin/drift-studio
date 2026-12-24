import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";

import { ownerReturn } from "../lib/ownerReturn";
import { mockApi } from "../test/fetch";
import { LoginPage } from "./LoginPage";
import { OwnerLayout, useOwner } from "./OwnerLayout";

function Screen() {
  const { owner, run } = useOwner();
  return (
    <>
      <p>Signed in as {owner.username}</p>
      <button onClick={() => run(() => Promise.reject(new Error("x")), "never")}>Fail</button>
    </>
  );
}

function show() {
  render(
    <MemoryRouter initialEntries={["/owner"]}>
      <Routes>
        <Route path="owner_login" element={<LoginPage />} />
        <Route path="owner" element={<OwnerLayout />}>
          <Route index element={<Screen />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

test("no session shows the login form; logging in opens the screen", async () => {
  let loggedIn = false;
  const fetch = mockApi({
    "GET /auth/me": () => (loggedIn ? { body: { username: "admin" } } : { status: 401, body: { detail: "Please log in." } }),
    "POST /auth/login": (init) => {
      const { password } = JSON.parse(String(init?.body));
      if (password !== "right") return { status: 401, body: { detail: "Wrong username or password." } };
      loggedIn = true;
      return { body: { username: "admin" } };
    },
  });
  show();
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Password"), "wrong");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Wrong username or password.");
  expect(screen.getByLabelText("Password")).toHaveValue("");

  await user.type(screen.getByLabelText("Password"), "right");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByText("Signed in as admin")).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Owner screens" })).toBeInTheDocument();
  expect(fetch.mock.calls.some(([url]) => url === "/api/v1/auth/login")).toBe(true);
});

test("two-step login asks for the code after the password", async () => {
  let loggedIn = false;
  mockApi({
    "GET /auth/me": () => (loggedIn ? { body: { username: "admin" } } : { status: 401, body: { detail: "Please log in." } }),
    "POST /auth/login": (init) => {
      const { code } = JSON.parse(String(init?.body));
      if (!code) return { status: 428, body: { detail: "Enter the 6-digit code." } };
      if (code !== "123456") return { status: 401, body: { detail: "That code didn't work." } };
      loggedIn = true;
      return { body: { username: "admin" } };
    },
  });
  show();
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Password"), "right");
  expect(screen.queryByLabelText(/6-digit code/)).toBeNull();
  await user.click(screen.getByRole("button", { name: "Log in" }));
  await user.type(await screen.findByLabelText(/6-digit code/), "000000");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("That code didn't work.");
  await user.type(screen.getByLabelText(/6-digit code/), "123456"); // the password is still filled in
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByText("Signed in as admin")).toBeInTheDocument();
});

test("an existing session goes straight in, and failed actions flash an error", async () => {
  mockApi({ "GET /auth/me": { body: { username: "admin" } } });
  show();
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Fail" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong.");
});

test("a server with owner login switched off says so", async () => {
  mockApi({ "GET /auth/me": { status: 404, body: { detail: "Owner login is switched off." } } });
  show();
  expect(await screen.findByRole("alert")).toHaveTextContent(/switched off/);
});

test("log out ends the session", async () => {
  const fetch = mockApi({ "GET /auth/me": { body: { username: "admin" } }, "POST /auth/logout": { status: 204 } });
  show();
  const user = userEvent.setup();
  const logout = await screen.findByRole("button", { name: "Log out" });
  expect(ownerReturn.get()).toBe("/owner"); // the site can lead back here
  await user.click(logout);
  expect(await screen.findByRole("button", { name: "Log in" })).toBeInTheDocument();
  expect(ownerReturn.get()).toBeNull();
  expect(fetch.mock.calls.some(([url, init]) => url === "/api/v1/auth/logout" && init?.method === "POST")).toBe(true);
});
