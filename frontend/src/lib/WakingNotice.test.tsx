import { act, render, screen } from "@testing-library/react";

import { SLOW_AFTER_MS, watch } from "./slowRequests";
import { WakingNotice } from "./WakingNotice";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

test("shows while a request is slow and goes away when it ends", async () => {
  render(<WakingNotice />);
  let finish = (_: string) => {};
  const work = watch(new Promise<string>((resolve) => (finish = resolve)));
  act(() => void vi.advanceTimersByTime(SLOW_AFTER_MS - 1));
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  act(() => void vi.advanceTimersByTime(1));
  expect(screen.getByRole("status")).toHaveTextContent(/waking up/);
  await act(async () => {
    finish("done");
    await work;
  });
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
});

test("a slow request that fails clears it too, and still fails", async () => {
  render(<WakingNotice />);
  let fail = (_: Error) => {};
  const work = watch(new Promise<never>((_, reject) => (fail = reject)));
  act(() => void vi.advanceTimersByTime(SLOW_AFTER_MS));
  await act(async () => {
    fail(new Error("x"));
    await expect(work).rejects.toThrow("x");
  });
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
});
