import { useState } from "react";

import { ownerApi, type BookingIn, type Lead, type OwnerClass, type OwnerClassBookingIn, type RoomOption } from "../api";
import { dayLabel, stamp, when } from "../lib/format";
import { FormModal } from "../lib/Modal";
import { useLoad } from "../lib/useLoad";
import { StatusSelect } from "./LeadsPage";
import { useOwner } from "./OwnerLayout";

const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local

/** Who made a class booking, by its `source`. */
const ENTERED_BY: Record<string, string> = { web: "Visitor", chat: "Visitor in chat", owner: "You" };

type Act = (action: () => Promise<unknown>, ok: string) => void;
type FormProps = { onClose: () => void; onSaved: () => void };

function ClassBookingForm({ classes, onClose, onSaved }: FormProps & { classes: OwnerClass[] }) {
  const { save } = useOwner();
  const [form, setForm] = useState({ class_id: "", name: "", contact: "", spots: "1" });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit() {
    const body: OwnerClassBookingIn = { ...form, class_id: Number(form.class_id) };
    const problem = await save(() => ownerApi.addClassBooking(body), `Booked for ${form.name}.`);
    if (!problem) onSaved();
    return problem;
  }

  return (
    <FormModal title="Add a class booking" submitLabel="Add booking" onSubmit={submit} onClose={onClose}>
      <div className="grid two">
        <div className="span-2">
          <label htmlFor="class_id">Class</label>
          <select id="class_id" required value={form.class_id} onChange={set("class_id")}>
            <option value="">Pick a class</option>
            {classes.map((c) => {
              const left = c.capacity == null ? null : c.capacity - c.booked;
              return (
                <option key={c.id} value={c.id} disabled={!left || left < 1}>
                  {when(c.starts_at!)} · {c.style} · {c.coach_raw} ({left == null ? "no capacity set" : left > 0 ? `${left} left` : "full"})
                </option>
              );
            })}
          </select>
        </div>
        <div><label htmlFor="b-name">Name</label><input id="b-name" required value={form.name} onChange={set("name")} /></div>
        <div><label htmlFor="b-contact">Contact</label><input id="b-contact" required value={form.contact} onChange={set("contact")} /></div>
        <div><label htmlFor="b-spots">Spots</label><input id="b-spots" type="number" min={1} required value={form.spots} onChange={set("spots")} /></div>
      </div>
    </FormModal>
  );
}

function RentalForm({ rooms, onClose, onSaved }: FormProps & { rooms: RoomOption[] }) {
  const { save } = useOwner();
  const [form, setForm] = useState<BookingIn>({ space_id: rooms[0]?.id ?? "", booking_date: "", start_time: "", end_time: "", booked_for: "", purpose: "", note: "" });
  const set = (k: keyof BookingIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit() {
    const problem = await save(() => ownerApi.addBooking(form), "Rental added.");
    if (!problem) onSaved();
    return problem;
  }

  return (
    <FormModal title="Add a studio rental" submitLabel="Add booking" onSubmit={submit} onClose={onClose}>
      <div className="grid two">
        <div>
          <label htmlFor="space_id">Room</label>
          <select id="space_id" required value={form.space_id} onChange={set("space_id")}>
            {rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div><label htmlFor="booking_date">Date</label><input id="booking_date" type="date" min={today()} required value={form.booking_date} onChange={set("booking_date")} /></div>
        <div><label htmlFor="start_time">From</label><input id="start_time" type="time" required value={form.start_time} onChange={set("start_time")} /></div>
        <div><label htmlFor="end_time">To</label><input id="end_time" type="time" required value={form.end_time} onChange={set("end_time")} /></div>
        <div><label htmlFor="booked_for">Booked for</label><input id="booked_for" required placeholder="Name or group" value={form.booked_for} onChange={set("booked_for")} /></div>
        <div><label htmlFor="purpose">Purpose</label><input id="purpose" placeholder="Rehearsal, birthday…" value={form.purpose ?? ""} onChange={set("purpose")} /></div>
        <div className="span-2"><label htmlFor="note">Note (only you see this)</label><textarea id="note" value={form.note ?? ""} onChange={set("note")} /></div>
      </div>
    </FormModal>
  );
}

function RequestRow({ lead, statuses, rooms, act }: { lead: Lead; statuses: string[]; rooms: RoomOption[]; act: Act }) {
  const wanted = rooms.find((r) => lead.space_id && r.space_ids.includes(lead.space_id));
  const [room, setRoom] = useState(wanted?.id ?? rooms[0]?.id ?? "");
  // Keep the exact use they asked for (rehearsal, shoot...) unless the owner picks another room.
  const spaceId = room === wanted?.id ? lead.space_id! : room;
  return (
    <tr>
      <td className="muted">{stamp(lead.created_at)}</td>
      <td>{lead.name ?? "—"}<br /><span className="muted">{lead.contact ?? "no contact given"}</span></td>
      <td>
        {lead.rental_date} {lead.start_time} · {lead.duration_hours} h · {lead.pax} pax
        <br />
        <span className="muted">{lead.purpose}</span>
      </td>
      <td><StatusSelect lead={lead} statuses={statuses} onChange={(s) => act(() => ownerApi.setLeadStatus(lead.id, s), "Status updated.")} /></td>
      <td className="nowrap">
        {lead.status === "booked" ? (
          <span className="pill booked">booked</span>
        ) : (
          <>
            {rooms.length > 1 && (
              <>
                <select aria-label="Room" value={room} onChange={(e) => setRoom(e.target.value)}>
                  {rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                </select>{" "}
              </>
            )}
            <button className="primary" type="button" onClick={() => act(() => ownerApi.bookRequest(lead.id, spaceId || null), "Request booked and marked as booked.")}>
              Book it
            </button>
          </>
        )}
      </td>
    </tr>
  );
}

type Tab = "classes" | "rentals" | "requests";

export function BookingsPage() {
  const { run } = useOwner();
  const classes = useLoad(ownerApi.classes);
  const classBookings = useLoad(ownerApi.classBookings);
  const schedule = useLoad(ownerApi.bookings);
  const requests = useLoad(() => ownerApi.leads("rental_inquiry"));
  const [tab, setTab] = useState<Tab>("classes");
  const [adding, setAdding] = useState(false);

  const rooms = schedule.data?.spaces ?? [];
  const roomName = (spaceId: string) => rooms.find((r) => r.space_ids.includes(spaceId))?.name ?? spaceId;
  const spots = classBookings.data ?? [];
  const rentals = schedule.data?.bookings ?? [];
  const leads = requests.data?.leads ?? [];

  const reload = () => Promise.all([classes.reload(), classBookings.reload(), schedule.reload(), requests.reload()]);
  const act: Act = async (action, ok) => {
    if (await run(action, ok)) await reload();
  };

  const saved = () => {
    setAdding(false);
    void reload();
  };

  const tabs: [Tab, string][] = [
    ["classes", `Class bookings (${spots.length})`],
    ["rentals", `Studio rentals (${rentals.length})`],
    ["requests", `Rental requests (${leads.length})`],
  ];

  return (
    <>
      <div className="page-bar">
        <h1>Bookings</h1>
        {tab !== "requests" && (
          <button type="button" className="primary" disabled={!(tab === "classes" ? classes.data : schedule.data)} onClick={() => setAdding(true)}>
            Add booking
          </button>
        )}
      </div>
      <div className="tabs" role="group" aria-label="Kind of booking">
        {tabs.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>
            {label}
          </button>
        ))}
      </div>

      {tab === "classes" && (
        <div className="card">
          <table>
            <thead>
              <tr><th>Class</th><th>Style</th><th>Coach</th><th>Name / contact</th><th>Spots</th><th>Booked by</th><th></th></tr>
            </thead>
            <tbody>
              {spots.map((b) => (
                <tr key={b.id}>
                  <td>{when(b.starts_at)}</td>
                  <td>{b.style}</td>
                  <td>{b.coach_raw}</td>
                  <td>{b.name}<br /><span className="muted">{b.contact}</span></td>
                  <td>{b.spots}</td>
                  <td className="muted">{ENTERED_BY[b.source] ?? "Visitor"}, #{b.id}</td>
                  <td>
                    <button className="danger" type="button" onClick={() => confirm(`Cancel ${b.name}'s booking?`) && act(() => ownerApi.cancelClassBooking(b.id), "Booking cancelled.")}>
                      Cancel
                    </button>
                  </td>
                </tr>
              ))}
              {!spots.length && <tr><td colSpan={7} className="muted">{classBookings.loading ? "Loading…" : "No class bookings yet."}</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {tab === "rentals" && (
        <>
          <p className="muted">The assistant tells visitors when a time is taken (never who booked it). It never says a time is free, so you can leave gaps.</p>
          <div className="card">
            <table>
              <thead>
                <tr><th>Date</th><th>Time</th><th>Room</th><th>Booked for</th><th>Purpose</th><th>Note</th><th></th></tr>
              </thead>
              <tbody>
                {rentals.map((b) => (
                  <tr key={b.id}>
                    <td>{dayLabel(b.booking_date)}</td>
                    <td>{b.start_time}–{b.end_time}</td>
                    <td>{roomName(b.space_id)}</td>
                    <td>{b.booked_for}</td>
                    <td>{b.purpose ?? ""}</td>
                    <td className="muted">{b.note ?? ""}</td>
                    <td>
                      <button className="danger" type="button" onClick={() => confirm("Remove this rental?") && act(() => ownerApi.removeBooking(b.id), "Rental removed.")}>
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
                {!rentals.length && <tr><td colSpan={7} className="muted">{schedule.loading ? "Loading…" : "No upcoming rentals."}</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "requests" && (
        <>
          <p className="muted">Sent from the chat. Contact the visitor, then <strong>Book it</strong> to add the rental and mark the request as booked.</p>
          <div className="card">
            <table>
              <thead>
                <tr><th>Received (UTC)</th><th>Name / contact</th><th>Wants</th><th>Status</th><th></th></tr>
              </thead>
              <tbody>
                {schedule.data && leads.map((l) => <RequestRow key={l.id} lead={l} statuses={requests.data?.statuses ?? []} rooms={rooms} act={act} />)}
                {!leads.length && <tr><td colSpan={5} className="muted">{requests.loading ? "Loading…" : "No rental requests yet."}</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}

      {adding && tab === "classes" && <ClassBookingForm classes={classes.data ?? []} onClose={() => setAdding(false)} onSaved={saved} />}
      {adding && tab === "rentals" && <RentalForm rooms={rooms} onClose={() => setAdding(false)} onSaved={saved} />}
    </>
  );
}
