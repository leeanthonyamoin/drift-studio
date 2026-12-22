import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useSearchParams } from "react-router";

import { ownerApi, type Room, type RoomIn, type StudioDetails, type Venue, type VenueIn } from "../api";
import { num } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

const opt = (v: number | null | undefined) => (v == null ? "" : num(v));

type FactSection = StudioDetails["sections"][number];

function FactsForm({ section, onSaved }: { section: FactSection; onSaved: () => void }) {
  const { run, flash } = useOwner();
  const original = Object.fromEntries(section.fields.map((f) => [f.key, f.text]));
  const [values, setValues] = useState<Record<string, string>>(original);
  const set = (key: string) => (e: { target: { value: string } }) => setValues({ ...values, [key]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    // Send only what changed, so an untouched JSON field is never rewritten.
    const changed = Object.fromEntries(Object.entries(values).filter(([k, v]) => v !== original[k]));
    let saved = 0;
    const ok = await run(async () => {
      saved = (await ownerApi.saveFacts(changed)).changed;
    }, "Saved.");
    if (!ok) return;
    flash("ok", `${section.title} saved (${saved} changed).`);
    onSaved();
  }

  return (
    <form onSubmit={submit}>
      <div className="fields">
        {section.fields.map((f) => (
          <div key={f.key}>
            <label htmlFor={f.key}>{f.label}{f.is_json && " (JSON list)"}</label>
            {f.is_json || f.text.length > 70 ? (
              <textarea id={f.key} className={f.is_json ? "json" : undefined} value={values[f.key]} onChange={set(f.key)} />
            ) : (
              <input id={f.key} placeholder="Not confirmed" value={values[f.key]} onChange={set(f.key)} />
            )}
          </div>
        ))}
      </div>
      <div className="actions"><button className="primary">Save {section.title.toLowerCase()}</button></div>
    </form>
  );
}

function VenueForm({ venue, onSaved }: { venue: Venue; onSaved: () => void }) {
  const { run } = useOwner();
  const [form, setForm] = useState<VenueIn>({
    address: venue.address ?? "",
    open_time: venue.open_time ?? "",
    close_time: venue.close_time ?? "",
    days: venue.days ?? "",
    minimum_booking_hours: opt(venue.min_booking_hours),
    minimum_notice_hours: opt(venue.min_notice_hours),
    booking_url: venue.booking_url ?? "",
  });
  const set = (k: keyof VenueIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const id = (k: string) => `${k}-${venue.id}`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await run(() => ownerApi.saveVenue(venue.id, form), "Hours and rental rules saved.")) onSaved();
  }

  return (
    <form onSubmit={submit}>
      <div className="grid two">
        <div className="span-2"><label htmlFor={id("address")}>Address</label><input id={id("address")} value={form.address ?? ""} onChange={set("address")} /></div>
        <div><label htmlFor={id("open")}>Opens</label><input id={id("open")} type="time" value={form.open_time ?? ""} onChange={set("open_time")} /></div>
        <div><label htmlFor={id("close")}>Closes</label><input id={id("close")} type="time" value={form.close_time ?? ""} onChange={set("close_time")} /></div>
        <div className="span-2"><label htmlFor={id("days")}>Days open</label><input id={id("days")} placeholder="every day" value={form.days ?? ""} onChange={set("days")} /></div>
        <div><label htmlFor={id("min")}>Minimum rental (hours)</label><input id={id("min")} inputMode="decimal" value={form.minimum_booking_hours ?? ""} onChange={set("minimum_booking_hours")} /></div>
        <div><label htmlFor={id("notice")}>Minimum notice (hours)</label><input id={id("notice")} inputMode="decimal" value={form.minimum_notice_hours ?? ""} onChange={set("minimum_notice_hours")} /></div>
        <div className="span-2"><label htmlFor={id("url")}>Booking link (optional)</label><input id={id("url")} value={form.booking_url ?? ""} onChange={set("booking_url")} /></div>
      </div>
      <div className="actions"><button className="primary">Save hours and rules</button></div>
    </form>
  );
}

/** One room: its size and capacity once, and a rate for each use. */
function RoomForm({ room, onSaved }: { room: Room; onSaved: () => void }) {
  const { run } = useOwner();
  const [form, setForm] = useState({ name: room.name, size_sqm: opt(room.size_sqm), capacity_pax: opt(room.capacity_pax), capacity_is_max: room.capacity_is_max });
  const [rates, setRates] = useState<Record<string, string>>(() => Object.fromEntries(room.rates.map((r) => [r.space_id, opt(r.rate_php_per_hour)])));
  const set = (k: "name" | "size_sqm" | "capacity_pax") => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const id = (k: string) => `${k}-${room.id}`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: RoomIn = { ...form, rates };
    if (await run(() => ownerApi.saveRoom(room.id, body), `${form.name} saved.`)) onSaved();
  }

  return (
    <form onSubmit={submit}>
      <div className="grid two">
        <div className="span-2"><label htmlFor={id("name")}>Room name</label><input id={id("name")} required value={form.name} onChange={set("name")} /></div>
        <div><label htmlFor={id("size")}>Size (sqm)</label><input id={id("size")} inputMode="numeric" placeholder="Not confirmed" value={form.size_sqm} onChange={set("size_sqm")} /></div>
        <div><label htmlFor={id("cap")}>Capacity (people)</label><input id={id("cap")} inputMode="numeric" placeholder="Not confirmed" value={form.capacity_pax} onChange={set("capacity_pax")} /></div>
        <label className="check span-2">
          <input type="checkbox" checked={form.capacity_is_max} onChange={(e) => setForm({ ...form, capacity_is_max: e.target.checked })} /> Capacity is a hard maximum
        </label>
      </div>
      <h3>Rates (₱ per hour)</h3>
      <div className="grid two">
        {room.rates.map((r) => (
          <div key={r.space_id}>
            <label htmlFor={`rate-${r.space_id}`}>{r.use}</label>
            <input id={`rate-${r.space_id}`} inputMode="numeric" placeholder="Not confirmed" value={rates[r.space_id]} onChange={(e) => setRates({ ...rates, [r.space_id]: e.target.value })} />
          </div>
        ))}
      </div>
      <div className="actions"><button className="primary">Save room</button></div>
    </form>
  );
}

export function StudioPage() {
  const { data, error, reload } = useLoad(ownerApi.studio);
  const [params, setParams] = useSearchParams();
  const [version, setVersion] = useState<Record<string, number>>({});

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [params]);

  if (!data) return <p className="muted">{error ? error.message : "Loading…"}</p>;

  /** After a save, reload and rebuild that one form from what was stored; the others keep unsaved edits. */
  const savedIn = (key: string) => async () => {
    await reload();
    setVersion((v) => ({ ...v, [key]: (v[key] ?? 0) + 1 }));
  };

  const many = data.venues.length > 1;
  const sections: { key: string; title: string; form: ReactNode }[] = [
    ...data.sections.map((s) => ({ key: s.key, title: s.title, form: <FactsForm key={version[s.key]} section={s} onSaved={savedIn(s.key)} /> })),
    ...data.venues.flatMap((v) => [
      {
        key: `venue-${v.id}`,
        title: many ? `${v.name}: hours and rules` : "Hours and rental rules",
        form: <VenueForm key={version[`venue-${v.id}`]} venue={v} onSaved={savedIn(`venue-${v.id}`)} />,
      },
      ...v.rooms.map((r) => ({ key: `room-${r.id}`, title: r.name, form: <RoomForm key={version[`room-${r.id}`]} room={r} onSaved={savedIn(`room-${r.id}`)} /> })),
    ]),
  ];
  const current = sections.find((s) => s.key === params.get("section")) ?? sections[0];

  return (
    <>
      <h1>Studio</h1>
      <p className="muted">
        What the site shows and the assistant may say. Leave a field empty if it isn't confirmed: the assistant then says it isn't sure and passes the question to you.
      </p>
      <div className="settings">
        <nav className="settings-nav" aria-label="Studio settings">
          {sections.map((s) => (
            <button key={s.key} type="button" aria-current={s === current} onClick={() => setParams({ section: s.key }, { replace: true })}>
              {s.title}
            </button>
          ))}
        </nav>
        {/* Every form stays mounted, so switching sections never loses what was typed. */}
        <div>
          {sections.map((s) => (
            <section key={s.key} className="card" hidden={s !== current} aria-label={s.title}>
              <h2>{s.title}</h2>
              {s.form}
            </section>
          ))}
        </div>
      </div>
    </>
  );
}
