import { useMemo, useState } from "react";

import { publicApi, type Schedule, type ScheduleClass } from "../api";
import { CHAT_ENABLED } from "../lib/chat";
import { dateBlock, peso } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { BookClass, spotsText } from "./BookClass";
import { Icon } from "./Icon";
import { AskButton, LoadError, PageHead } from "./SiteLayout";

type Filters = { style: string; coach: string };

function matches(c: ScheduleClass, f: Filters): boolean {
  return (!f.style || c.style === f.style) && (!f.coach || c.coaches.some((n) => n.toLowerCase() === f.coach));
}

/** How many classes in each week pass the filters. */
export function weekCounts(schedule: Schedule, f: Filters): Record<string, number> {
  return Object.fromEntries(
    schedule.weeks.map((w) => [w.id, w.days.reduce((n, d) => n + d.classes.filter((c) => matches(c, f)).length, 0)]),
  );
}

function Spots({ c }: { c: ScheduleClass }) {
  if (c.spots_left == null) return null;
  const tone = c.spots_left === 0 ? " is-full" : c.spots_left <= 5 ? " is-low" : "";
  return <span className={`t-spots${tone}`}>{c.spots_left === 0 ? "Full" : `${spotsText(c.spots_left)} left`} <small>of {c.capacity}</small></span>;
}

function Ticket({ c, onBook }: { c: ScheduleClass; onBook: (c: ScheduleClass) => void }) {
  const coaches = c.coaches.join(" x ");
  return (
    <li className="ticket">
      <time className="t-time">{c.time}</time>
      <div className="t-main">
        <strong className="t-style">
          {c.style}
          {c.level && <> <span className="level">{c.level}</span></>}
        </strong>
        <span className="t-coach">
          with {coaches}
          {c.piece && ` · ${c.piece}`}
        </span>
      </div>
      <Spots c={c} />
      <span className="t-price">{peso(c.price_php) ?? "Price TBA"}</span>
      {c.spots_left != null && (
        <button type="button" className="btn small t-book" disabled={c.spots_left === 0} onClick={() => onBook(c)} aria-label={`Book ${c.style} at ${c.time}`}>
          Book
        </button>
      )}
      {c.spots_left == null && c.register_url ? (
        <a className="t-go" href={c.register_url} target="_blank" rel="noopener" aria-label={`Register for ${c.style} at ${c.time}`}>
          <Icon name="arrow" size={20} />
        </a>
      ) : (
        <AskButton className="t-go" text={c.ask} label={`Ask about ${c.style} at ${c.time}`}>
          <Icon name="chat" size={20} />
        </AskButton>
      )}
    </li>
  );
}

function Agenda({ schedule, onBook }: { schedule: Schedule; onBook: (c: ScheduleClass) => void }) {
  const [weekId, setWeekId] = useState(schedule.weeks[0]?.id);
  const [filters, setFilters] = useState<Filters>({ style: "", coach: "" });
  const filtering = Boolean(filters.style || filters.coach);
  const counts = useMemo(() => weekCounts(schedule, filters), [schedule, filters]);
  const week = schedule.weeks.find((w) => w.id === weekId) ?? schedule.weeks[0];
  const other = schedule.weeks.find((w) => w.id !== week.id && counts[w.id] > 0);

  return (
    <>
      <div className="agenda-controls">
        <div className="weeks" role="tablist" aria-label="Pick a week">
          {schedule.weeks.map((w) => (
            <button
              key={w.id}
              className="week"
              type="button"
              role="tab"
              aria-selected={w.id === week.id}
              aria-controls={w.id}
              onClick={() => setWeekId(w.id)}
            >
              <strong>{w.name}</strong>
              <span>{w.range}</span>
            </button>
          ))}
        </div>
        <label className="coach-pick">
          <span>Coach</span>
          <select value={filters.coach} onChange={(e) => setFilters({ ...filters, coach: e.target.value })}>
            <option value="">Anyone</option>
            {schedule.coaches.map((c) => (
              <option key={c} value={c.toLowerCase()}>
                {c}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="chips" role="group" aria-label="Filter by style">
        {["", ...schedule.styles].map((s) => (
          <button key={s || "all"} type="button" className="chip" aria-pressed={filters.style === s} onClick={() => setFilters({ ...filters, style: s })}>
            <span>{s || "All styles"}</span>
          </button>
        ))}
      </div>

      <section className={`agenda${filtering ? " is-filtering" : ""}`} id={week.id} role="tabpanel" aria-label={`${week.name}, ${week.range}`}>
        {week.days.map((d) => {
          const shown = d.classes.filter((c) => matches(c, filters));
          if (filtering && !shown.length) return null; // with a filter on, days without a match are hidden
          const b = dateBlock(d.date);
          return (
            <div key={d.date} className={`agenda-day${shown.length ? "" : " is-rest"}`}>
              <div className={`date-block${d.today ? " is-today" : ""}`}>
                <span className="dow">{d.today ? "Today" : b.dow}</span>
                <span className="num">{b.num}</span>
                <span className="mon">{b.mon}</span>
              </div>
              <ol className="tickets" role="list">
                {shown.map((c) => (
                  <Ticket key={c.id} c={c} onBook={onBook} />
                ))}
                <li className="rest">No classes</li>
              </ol>
            </div>
          );
        })}
        {filtering && counts[week.id] === 0 && (
          <p className="week-empty">
            {other ? "None this week. " : "Nothing matches these filters in the next two weeks."}
            {other && (
              <button type="button" className="btn ghost small" onClick={() => setWeekId(other.id)}>
                See {counts[other.id]} in {other.name.toLowerCase()}
              </button>
            )}
          </p>
        )}
      </section>
      {CHAT_ENABLED && (
        <p className="fine">
          Questions about a class? Tap <Icon name="chat" size={14} /> to ask the assistant.
        </p>
      )}
    </>
  );
}

export function ClassesPage() {
  const { data, error, reload } = useLoad(publicApi.classes);
  const [booking, setBooking] = useState<ScheduleClass | null>(null);
  return (
    <main id="main" className="page">
      <PageHead pageKey="classes" />
      {error && <LoadError message={error.message} />}
      {data && !data.count && (
        <div className="panel empty">
          <p>No classes are on the schedule for the next two weeks.</p>
          <AskButton text="When is the next class at Drift Studio?">
            <Icon name="chat" size={16} />
            Ask the assistant
          </AskButton>
        </div>
      )}
      {data && data.count > 0 && <Agenda schedule={data} onBook={setBooking} />}
      {booking && <BookClass c={booking} onClose={() => setBooking(null)} onBooked={() => void reload()} />}
    </main>
  );
}
