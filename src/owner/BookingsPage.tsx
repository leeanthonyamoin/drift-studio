import { useState, type FormEvent } from "react";

import { ownerApi, type BookingIn, type Lead } from "../api";
import { dayLabel, stamp } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { StatusSelect } from "./LeadsPage";
import { useOwner } from "./OwnerLayout";

const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local
const EMPTY: BookingIn = { space_id: "", booking_date: "", start_time: "", end_time: "", booked_for: "", purpose: "", note: "" };

function RequestRow({ lead, statuses, spaces, act }: { lead: Lead; statuses: string[]; spaces: { id: string; name: string }[]; act: (a: () => Promise<unknown>, ok: string) => void }) {
  const [space, setSpace] = useState(lead.space_id ?? spaces[0]?.id ?? "");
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
            <select aria-label="Space" value={space} onChange={(e) => setSpace(e.target.value)}>
              {spaces.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>{" "}
            <button className="primary" type="button" onClick={() => act(() => ownerApi.bookRequest(lead.id, space || null), "Request booked and marked as booked.")}>
              Book it
            </button>
          </>
        )}
      </td>
    </tr>
  );
}

export function BookingsPage() {
  const { run } = useOwner();
  const schedule = useLoad(ownerApi.bookings);
  const requests = useLoad(() => ownerApi.leads("rental_inquiry"));
  const [form, setForm] = useState<BookingIn>(EMPTY);
  const set = (k: keyof BookingIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const spaces = schedule.data?.spaces ?? [];
  const names = Object.fromEntries(spaces.map((s) => [s.id, s.name]));
  const bookings = schedule.data?.bookings ?? [];
  const leads = requests.data?.leads ?? [];

  async function act(action: () => Promise<unknown>, ok: string): Promise<boolean> {
    const done = await run(action, ok);
    if (done) await Promise.all([schedule.reload(), requests.reload()]);
    return done;
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await act(() => ownerApi.addBooking({ ...form, space_id: form.space_id || spaces[0]?.id || "" }), "Booking added.")) setForm(EMPTY);
  }

  return (
    <>
      <h1>Update booking schedule</h1>
      <p className="muted">
        Confirmed studio rentals. The assistant tells visitors when a time is already taken (never who booked it). It never says a time is free, so you can leave gaps.
      </p>

      <div className="card pad">
        <h2>Add a booking</h2>
        <form onSubmit={submit}>
          <div className="grid">
            <div>
              <label htmlFor="space_id">Space</label>
              <select id="space_id" required style={{ width: "100%" }} value={form.space_id || spaces[0]?.id || ""} onChange={set("space_id")}>
                {spaces.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div><label htmlFor="booking_date">Date</label><input id="booking_date" type="date" min={today()} required value={form.booking_date} onChange={set("booking_date")} /></div>
            <div><label htmlFor="start_time">From</label><input id="start_time" type="time" required value={form.start_time} onChange={set("start_time")} /></div>
            <div><label htmlFor="end_time">To</label><input id="end_time" type="time" required value={form.end_time} onChange={set("end_time")} /></div>
            <div><label htmlFor="booked_for">Booked for</label><input id="booked_for" required placeholder="Name or group" value={form.booked_for} onChange={set("booked_for")} /></div>
            <div><label htmlFor="purpose">Purpose</label><input id="purpose" placeholder="Rehearsal, birthday…" value={form.purpose ?? ""} onChange={set("purpose")} /></div>
          </div>
          <div style={{ marginTop: 12 }}><label htmlFor="note">Note (owner only)</label><input id="note" value={form.note ?? ""} onChange={set("note")} /></div>
          <div className="actions"><button className="primary">Add booking</button></div>
        </form>
      </div>

      <h2>Upcoming bookings ({bookings.length})</h2>
      <div className="card">
        <table>
          <thead>
            <tr><th>Date</th><th>Time</th><th>Space</th><th>Booked for</th><th>Purpose</th><th>Note</th><th></th></tr>
          </thead>
          <tbody>
            {bookings.map((b) => (
              <tr key={b.id}>
                <td>{dayLabel(b.booking_date)}</td>
                <td>{b.start_time}–{b.end_time}</td>
                <td>{names[b.space_id] ?? b.space_id}</td>
                <td>{b.booked_for}</td>
                <td>{b.purpose ?? ""}</td>
                <td className="muted">{b.note ?? ""}</td>
                <td>
                  <button className="danger" type="button" onClick={() => confirm("Remove this booking?") && act(() => ownerApi.removeBooking(b.id), "Booking removed.")}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
            {!bookings.length && <tr><td colSpan={7} className="muted">{schedule.loading ? "Loading…" : "No upcoming bookings."}</td></tr>}
          </tbody>
        </table>
      </div>

      <h2>Rental requests from the chat ({leads.length})</h2>
      <p className="muted">Contact the visitor, then <strong>Book it</strong> to add the booking and mark the request as booked.</p>
      <div className="card">
        <table>
          <thead>
            <tr><th>Received (UTC)</th><th>Name / contact</th><th>Wants</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <RequestRow key={l.id} lead={l} statuses={requests.data?.statuses ?? []} spaces={spaces} act={act} />
            ))}
            {!leads.length && <tr><td colSpan={5} className="muted">{requests.loading ? "Loading…" : "No rental requests yet."}</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
