import { useState } from "react";
import { Link } from "react-router";

import { ownerApi, type ClassIn, type Coach, type OwnerClass } from "../api";
import { peso, when } from "../lib/format";
import { FormModal } from "../lib/Modal";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

type Form = Omit<ClassIn, "coach_ids"> & { coach_ids: (number | null)[] };

const EMPTY: Form = { coach_ids: [null, null], style: "", piece: "", class_date: "", start_time: "", price_php: "", capacity: "20" };

function formOf(c: OwnerClass, coaches: Coach[]): Form {
  const [date, time = ""] = (c.starts_at ?? "").split("T");
  const ids: (number | null)[] = c.coaches.map((n) => coaches.find((p) => p.name.toLowerCase() === n.toLowerCase())?.id ?? null);
  while (ids.length < 2) ids.push(null); // always room for a second coach
  return {
    coach_ids: ids,
    style: c.style ?? "",
    piece: c.piece ?? "",
    class_date: date,
    start_time: time.slice(0, 5),
    price_php: c.price_php != null ? String(c.price_php) : "",
    capacity: c.capacity != null ? String(c.capacity) : "",
  };
}

function ClassForm({ editing, coaches, onClose, onSaved }: { editing: OwnerClass | null; coaches: Coach[]; onClose: () => void; onSaved: () => void }) {
  const { save } = useOwner();
  const [form, setForm] = useState<Form>(() => (editing ? formOf(editing, coaches) : EMPTY));
  const set = (k: Exclude<keyof Form, "coach_ids">) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit() {
    const body: ClassIn = { ...form, coach_ids: form.coach_ids.filter((id) => id !== null) };
    const problem = editing
      ? await save(() => ownerApi.saveClass(editing.id, body), "Class updated.")
      : await save(() => ownerApi.addClass(body), `Added ${form.style}.`);
    if (!problem) onSaved();
    return problem;
  }

  return (
    <FormModal title={editing ? "Edit class" : "Add a class"} submitLabel={editing ? "Save class" : "Add class"} onSubmit={submit} onClose={onClose}>
      <div className="grid two">
        {form.coach_ids.map((picked, i) => (
          <div key={i}>
            <label htmlFor={`coach-${i}`}>{i === 0 ? "Coach" : i === 1 ? "Second coach (optional)" : `Coach ${i + 1} (optional)`}</label>
            <select
              id={`coach-${i}`}
              required={i === 0}
              value={picked ?? ""}
              onChange={(e) => setForm({ ...form, coach_ids: form.coach_ids.map((id, n) => (n === i ? Number(e.target.value) || null : id)) })}
            >
              <option value="">{i === 0 ? "Pick a coach" : "None"}</option>
              {coaches.map((c) => (
                <option key={c.id} value={c.id} disabled={c.id !== picked && form.coach_ids.includes(c.id)}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
        ))}
        <div className="span-2 muted">
          Not on the list? <Link to="/owner/coaches">Add a coach profile</Link> first.
        </div>
        <div><label htmlFor="style">Style and level</label><input id="style" required placeholder="HIP HOP (BEGINNER)" value={form.style} onChange={set("style")} /></div>
        <div><label htmlFor="piece">Piece / song (optional)</label><input id="piece" value={form.piece ?? ""} onChange={set("piece")} /></div>
        <div><label htmlFor="class_date">Date</label><input id="class_date" type="date" required value={form.class_date} onChange={set("class_date")} /></div>
        <div><label htmlFor="start_time">Start time</label><input id="start_time" type="time" required value={form.start_time} onChange={set("start_time")} /></div>
        <div><label htmlFor="price_php">Price (₱)</label><input id="price_php" inputMode="decimal" required value={form.price_php} onChange={set("price_php")} /></div>
        <div>
          <label htmlFor="capacity">Class capacity (spots)</label>
          <input id="capacity" type="number" min={Math.max(1, editing?.booked ?? 1)} required value={form.capacity} onChange={set("capacity")} />
        </div>
      </div>
    </FormModal>
  );
}

function Spots({ c }: { c: OwnerClass }) {
  if (c.capacity == null) return <span className="muted">Not set</span>;
  const full = c.booked >= c.capacity;
  return <span className={`pill${full ? " handoff" : ""}`}>{c.booked} / {c.capacity}{full && " · full"}</span>;
}

export function ClassesPage() {
  const { run } = useOwner();
  const { data, loading, reload } = useLoad(ownerApi.classes);
  const coaches = useLoad(ownerApi.coaches);
  const [open, setOpen] = useState<OwnerClass | "new" | null>(null);

  async function remove(c: OwnerClass) {
    if (confirm("Remove this class from the schedule?") && (await run(() => ownerApi.removeClass(c.id), "Class removed."))) await reload();
  }

  const rows = data ?? [];
  return (
    <>
      <div className="page-bar">
        <h1>Classes ({rows.length})</h1>
        <button type="button" className="primary" disabled={!coaches.data} onClick={() => setOpen("new")}>Add class</button>
      </div>
      <p className="muted">The next six weeks. This is what the site shows, visitors book and the assistant quotes.</p>

      <div className="card">
        <table>
          <thead>
            <tr><th>When</th><th>Style</th><th>Coach</th><th>Price</th><th>Booked / capacity</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>{r.starts_at ? when(r.starts_at) : "—"}</td>
                <td>{r.style}{r.piece && <span className="muted"> '{r.piece}'</span>}</td>
                <td>{r.coach_raw}</td>
                <td>{peso(r.price_php) ?? "—"}</td>
                <td className="nowrap"><Spots c={r} /></td>
                <td className="nowrap">
                  <button type="button" disabled={!coaches.data} onClick={() => setOpen(r)}>Edit</button>{" "}
                  <button className="danger" type="button" onClick={() => remove(r)}>Remove</button>
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={6} className="muted">{loading ? "Loading…" : "No upcoming classes yet."}</td></tr>}
          </tbody>
        </table>
      </div>

      {open && coaches.data && (
        <ClassForm
          editing={open === "new" ? null : open}
          coaches={coaches.data}
          onClose={() => setOpen(null)}
          onSaved={() => {
            setOpen(null);
            void reload();
          }}
        />
      )}
    </>
  );
}
