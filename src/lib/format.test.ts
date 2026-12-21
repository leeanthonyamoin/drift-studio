import { clock, dateBlock, dayLabel, num, peso, stamp, when } from "./format";

test("studio-local dates and times, independent of the browser's zone", () => {
  expect(dayLabel("2026-12-23")).toBe("Wed, Dec 23");
  expect(dateBlock("2026-12-21")).toEqual({ dow: "Mon", num: 21, mon: "Dec" });
  expect(clock("19:00")).toBe("7:00 PM");
  expect(clock("00:30")).toBe("12:30 AM");
  expect(when("2026-12-23T19:00:00")).toBe("Wed, Dec 23 · 7:00 PM");
  expect(stamp("2026-12-21T13:41:51.123")).toBe("2026-12-21 13:41");
});

test("money and numbers", () => {
  expect(peso(1200)).toBe("₱1,200");
  expect(peso(null)).toBeNull();
  expect(num(2)).toBe("2");
  expect(num(1.5)).toBe("1.5");
});
