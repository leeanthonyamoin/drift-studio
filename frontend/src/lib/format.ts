// Display formats shared by the pages. Dates from the API are studio-local wall
// times without an offset, so they are parsed as parts, never through the browser's time zone.

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

type Parts = { y: number; m: number; d: number; hh: number; mm: number };

function parts(value: string): Parts {
  const [date, time = "00:00"] = value.split("T");
  const [y, m, d] = date.split("-").map(Number);
  const [hh, mm] = time.split(":").map(Number);
  return { y, m, d, hh, mm };
}

function weekday(p: Parts): string {
  return DAYS[new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay()];
}

/** "2026-12-23" -> "Wed, Dec 23" */
export function dayLabel(value: string): string {
  const p = parts(value);
  return `${weekday(p)}, ${MONTHS[p.m - 1]} ${p.d}`;
}

/** "2026-12-23" -> { dow: "Wed", num: 23, mon: "Dec" } */
export function dateBlock(value: string): { dow: string; num: number; mon: string } {
  const p = parts(value);
  return { dow: weekday(p), num: p.d, mon: MONTHS[p.m - 1] };
}

/** "19:00" or "2026-12-23T19:00:00" -> "7:00 PM" */
export function clock(value: string): string {
  const { hh, mm } = value.includes("T") ? parts(value) : parts(`2000-01-01T${value}`);
  const h12 = hh % 12 || 12;
  return `${h12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "AM" : "PM"}`;
}

/** "2026-12-23T19:00:00" -> "Wed, Dec 23 · 7:00 PM" */
export function when(value: string): string {
  return `${dayLabel(value)} · ${clock(value)}`;
}

/** Audit timestamps are UTC: "2026-12-21T13:41:51" -> "2026-12-21 13:41" */
export function stamp(value: string): string {
  return value.slice(0, 16).replace("T", " ");
}

/** 1200 -> "₱1,200" */
export function peso(amount: number | null | undefined): string | null {
  return amount == null ? null : `₱${amount.toLocaleString("en-PH", { maximumFractionDigits: 2 })}`;
}

/** 2.0 -> "2", 1.5 -> "1.5" */
export function num(value: number): string {
  return String(Number(value.toFixed(1)));
}
