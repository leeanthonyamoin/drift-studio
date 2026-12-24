import { useState } from "react";

import { ApiError, publicApi, type ClassBooked, type ScheduleClass } from "../api";
import { when } from "../lib/format";
import { FormModal, Modal } from "../lib/Modal";

/** The most spots one visitor can book online (the backend checks this too). */
const MAX_SPOTS = 5;

export const spotsText = (n: number) => `${n} ${n === 1 ? "spot" : "spots"}`;

/** Book spots in one class. `onBooked` runs after a successful booking, so the page can refresh its counts. */
export function BookClass({ c, onClose, onBooked }: { c: ScheduleClass; onClose: () => void; onBooked: () => void }) {
  const [form, setForm] = useState({ name: "", contact: "", spots: 1, leave_empty: "" });
  const [done, setDone] = useState<ClassBooked | null>(null);
  const most = Math.min(MAX_SPOTS, c.spots_left ?? 1);
  const title = `${c.style}${c.level ? ` (${c.level})` : ""}`;

  async function submit(): Promise<string | null> {
    try {
      setDone(await publicApi.bookClass(c.id, form));
      onBooked();
      return null;
    } catch (err) {
      onBooked(); // the class may have filled up meanwhile
      return err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
    }
  }

  if (done) {
    return (
      <Modal title="Your spot is saved" onClose={onClose}>
        <p className="book-class">
          <strong>{title}</strong>
          <span>{when(done.starts_at)} with {c.coaches.join(" x ")}</span>
        </p>
        <p>
          {spotsText(done.spots)} for {form.name}. Your reference is <strong>#{done.reference}</strong>.
        </p>
        <p className="fine">Demo site: this is saved for this demo only and is not a real booking.</p>
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>Done</button>
        </div>
      </Modal>
    );
  }

  return (
    <FormModal title="Book a class" submitLabel="Book" onSubmit={submit} onClose={onClose} buttonClass={{ submit: "btn", cancel: "btn ghost" }}>
      <p className="book-class">
        <strong>{title}</strong>
        <span>{when(c.starts_at)} with {c.coaches.join(" x ")}</span>
        <span>{c.spots_left} of {c.capacity} spots left</span>
      </p>
      <div className="book-fields">
        <label>
          Name
          <input required maxLength={150} autoComplete="name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Mobile number or email
          <input required maxLength={200} value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
        </label>
        <label>
          Spots
          <select value={form.spots} onChange={(e) => setForm({ ...form, spots: Number(e.target.value) })}>
            {Array.from({ length: most }, (_, i) => i + 1).map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </label>
      </div>
      {/* Only bots see and fill this in; the backend refuses the booking if they do. */}
      <div hidden>
        <input name="leave_empty" aria-label="Leave empty" tabIndex={-1} autoComplete="off" value={form.leave_empty} onChange={(e) => setForm({ ...form, leave_empty: e.target.value })} />
      </div>
      <p className="fine">
        Demo site: what you enter is saved for this demo only and is not a real booking. See the{" "}
        <a href="/privacy" target="_blank">Privacy Policy</a> and <a href="/terms" target="_blank">Terms & Conditions</a>.
      </p>
    </FormModal>
  );
}
