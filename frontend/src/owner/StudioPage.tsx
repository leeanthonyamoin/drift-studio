import { useEffect, useState, type FormEvent } from "react";

import { ownerApi, type Space, type SpaceIn, type Venue, type VenueIn } from "../api";
import { num } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

const opt = (v: number | null | undefined) => (v == null ? "" : num(v));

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
    if (await run(() => ownerApi.saveVenue(venue.id, form), "Venue saved.")) onSaved();
  }

  return (
    <div className="card pad">
      <form onSubmit={submit}>
        <div className="grid">
          <div className="span-2"><label htmlFor={id("address")}>Address</label><input id={id("address")} value={form.address ?? ""} onChange={set("address")} /></div>
          <div><label htmlFor={id("open")}>Opens</label><input id={id("open")} type="time" value={form.open_time ?? ""} onChange={set("open_time")} /></div>
          <div><label htmlFor={id("close")}>Closes</label><input id={id("close")} type="time" value={form.close_time ?? ""} onChange={set("close_time")} /></div>
          <div><label htmlFor={id("days")}>Days open</label><input id={id("days")} placeholder="every day" value={form.days ?? ""} onChange={set("days")} /></div>
          <div><label htmlFor={id("min")}>Minimum booking (hours)</label><input id={id("min")} inputMode="decimal" value={form.minimum_booking_hours ?? ""} onChange={set("minimum_booking_hours")} /></div>
          <div><label htmlFor={id("notice")}>Minimum notice (hours)</label><input id={id("notice")} inputMode="decimal" value={form.minimum_notice_hours ?? ""} onChange={set("minimum_notice_hours")} /></div>
          <div className="span-2"><label htmlFor={id("url")}>Booking link (optional)</label><input id={id("url")} value={form.booking_url ?? ""} onChange={set("booking_url")} /></div>
        </div>
        <div className="actions"><button className="primary">Save venue</button></div>
      </form>
    </div>
  );
}

function SpaceForm({ space, onSaved }: { space: Space; onSaved: () => void }) {
  const { run } = useOwner();
  const [form, setForm] = useState<SpaceIn>({
    name: space.name,
    size_sqm: opt(space.size_sqm),
    rate_php_per_hour: opt(space.rate_php_per_hour),
    capacity_pax: opt(space.capacity_pax),
    capacity_is_max: space.capacity_is_max,
  });
  const set = (k: keyof SpaceIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const id = (k: string) => `${k}-${space.id}`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await run(() => ownerApi.saveSpace(space.id, form), "Space saved.")) onSaved();
  }

  return (
    <>
      <h2>Space: {space.name}</h2>
      <div className="card pad">
        <form onSubmit={submit}>
          <div className="grid">
            <div><label htmlFor={id("name")}>Name</label><input id={id("name")} required value={form.name} onChange={set("name")} /></div>
            <div><label htmlFor={id("size")}>Size (sqm)</label><input id={id("size")} inputMode="numeric" value={form.size_sqm ?? ""} onChange={set("size_sqm")} /></div>
            <div><label htmlFor={id("rate")}>Rate (₱ per hour)</label><input id={id("rate")} inputMode="numeric" placeholder="Not confirmed" value={form.rate_php_per_hour ?? ""} onChange={set("rate_php_per_hour")} /></div>
            <div><label htmlFor={id("cap")}>Capacity (people)</label><input id={id("cap")} inputMode="numeric" placeholder="Not confirmed" value={form.capacity_pax ?? ""} onChange={set("capacity_pax")} /></div>
            <div>
              <label className="check">
                <input type="checkbox" checked={!!form.capacity_is_max} onChange={(e) => setForm({ ...form, capacity_is_max: e.target.checked })} /> Capacity is a hard maximum
              </label>
            </div>
          </div>
          <div className="actions"><button className="primary">Save space</button></div>
        </form>
      </div>
    </>
  );
}

export function StudioPage() {
  const { run, flash } = useOwner();
  const { data, reload } = useLoad(ownerApi.studio);
  const [values, setValues] = useState<Record<string, string>>({});

  useEffect(() => {
    if (data) setValues(Object.fromEntries(data.sections.flatMap((s) => s.fields.map((f) => [f.key, f.text]))));
  }, [data]);

  async function saveFacts(e: FormEvent) {
    e.preventDefault();
    // Send only what changed, so an untouched JSON field is never rewritten.
    const original = Object.fromEntries(data!.sections.flatMap((s) => s.fields.map((f) => [f.key, f.text])));
    const changed = Object.fromEntries(Object.entries(values).filter(([k, v]) => v !== original[k]));
    let saved = 0;
    const ok = await run(async () => {
      saved = (await ownerApi.saveFacts(changed)).changed;
    }, "Studio details saved.");
    if (ok) flash("ok", `Saved (${saved} changed).`);
    await reload();
  }

  if (!data) return <p className="muted">Loading…</p>;
  return (
    <>
      <h1>Update studio details</h1>
      <p className="muted">
        What the site shows and the assistant may say about the studio. Leave a field empty if it isn't confirmed: the assistant then says it isn't sure and passes the question
        to you. Lists (like offerings) are edited as JSON.
      </p>

      <form onSubmit={saveFacts}>
        {data.sections.map((s) => (
          <div key={s.key}>
            <h2>{s.title}</h2>
            <div className="card pad">
              <div className="grid wide">
                {s.fields.map((f) => (
                  <div key={f.key}>
                    <label htmlFor={f.key}>{f.label}</label>
                    {f.is_json || f.text.length > 70 ? (
                      <textarea id={f.key} className={f.is_json ? "json" : undefined} value={values[f.key] ?? ""} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })} />
                    ) : (
                      <input id={f.key} placeholder="Not confirmed" value={values[f.key] ?? ""} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })} />
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
        <div className="actions"><button className="primary">Save studio details</button></div>
      </form>

      {data.venues.map((v) => (
        <div key={v.id}>
          <h2>{v.name}: hours and booking rules</h2>
          <VenueForm venue={v} onSaved={reload} />
          {v.spaces.map((s) => (
            <SpaceForm key={s.id} space={s} onSaved={reload} />
          ))}
        </div>
      ))}
    </>
  );
}
