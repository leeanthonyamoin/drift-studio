import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";

import { AppRoutes } from "../App";
import { mockApi } from "../test/fetch";

vi.mock("../lib/chat", () => ({ CHAT_ENABLED: false }));

const FAQS = { answered: [{ id: "a", question: "Is there parking?", answer: "Yes." }], waiting: [{ id: "w", question: "Any discounts?" }] };

test("with the chat off there is no bubble and nothing mentions the assistant", async () => {
  mockApi({
    "GET /public/faqs": { body: FAQS },
    "GET /public/contact": { body: { social: {}, unknown: [] } },
    "GET /auth/me": { status: 401, body: { detail: "Please log in." } },
  });
  render(
    <MemoryRouter initialEntries={["/faqs"]}>
      <AppRoutes />
    </MemoryRouter>,
  );
  expect(await screen.findByText("Any discounts?")).toBeInTheDocument();
  expect(window.driftChat).toBeUndefined();
  expect(document.getElementById("drift-chat-widget")).toBeNull();
  expect(screen.queryByRole("button", { name: /ask/i })).toBeNull();
  expect(document.body).not.toHaveTextContent(/assistant/i);
});
