import { mockApi } from "../test/fetch";
import { ApiError, del, get, post } from "./client";

test("calls /api/v1 on this site and returns JSON", async () => {
  const fetch = mockApi({ "GET /public/home": { body: { name: "Drift Studio" } } });
  expect(await get("/public/home")).toEqual({ name: "Drift Studio" });
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/public/home");
  expect(fetch.mock.calls[0][1]?.credentials).toBe("same-origin");
});

test("sends JSON bodies and handles 204", async () => {
  const fetch = mockApi({ "POST /owner/faqs": { status: 201, body: { id: "x" } }, "DELETE /owner/faqs/x": { status: 204 } });
  await post("/owner/faqs", { question: "Q?" });
  expect(fetch.mock.calls[0][1]?.headers).toEqual({ "Content-Type": "application/json" });
  expect(await del("/owner/faqs/x")).toBeUndefined();
});

test("errors carry the status and a readable message", async () => {
  mockApi({
    "GET /a": { status: 422, body: { detail: "Date must be a date like 2027-01-16." } },
    "GET /b": { status: 422, body: { detail: [{ msg: "Field required" }] } },
    "GET /c": { status: 500, body: null },
  });
  await expect(get("/a")).rejects.toEqual(new ApiError(422, "Date must be a date like 2027-01-16."));
  await expect(get("/b")).rejects.toThrow("Field required");
  await expect(get("/c")).rejects.toThrow("Something went wrong. Please try again.");
});
