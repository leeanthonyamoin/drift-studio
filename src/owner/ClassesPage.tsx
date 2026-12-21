import { useState, type FormEvent } from "react";

import { ownerApi, type ClassIn, type OwnerClass } from "../api";
import { peso, when } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

const EMPTY: ClassIn = { coaches: "", style: "", piece: "", class_date: "", start_time: "", price_php: "" };

function formOf(c: OwnerClass): ClassIn {
  const [date, time = ""] = (c.starts_at ?? "").split("T");
  return { coaches: c.coach_raw, style: c.style ?? "", piece: c.piece ?? "", class_date: date, start_time: time.slice(0, 5), price_php: c.price_php != null ? String(c.price_php) : "" };
}

export function ClassesPage() {
  const { run } = useOwner();
  const { data, loading, reload } = useLoad(ownerApi.classes);
  const [editing, setEditing] = useState<OwnerClass | null>(null);
  const [form, setForm] = useState<ClassIn>(EMPTY);
  const set = (k: keyof ClassIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  function edit(c: OwnerClass) {
    setEditing(c);
    setForm(formOf(c));
    window.scrollTo({ top: 0 });
  }

  function cancel() {
    setEditing(null);
    setForm(EMPTY);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const ok = editing
      ? await run(() => ownerApi.saveClass(editing.id, form), "Class updated.")
      : await run(() => ownerApi.addClass(form), `Added ${form.style} with ${form.coaches}.`);
    if (ok) {
      cancel();
      await reload();
    }
  }

  async function remove(c: OwnerClass) {
    if (confirm("Remove this class from the schedule?") && (await run(() => ownerApi.removeClass(c.id), "Class removed."))) await reload();
  }

  const rows = data ?? [];
  return (
    <>
      <h1>Update class details</h1>
      <p className="muted">
        The schedule the site shows and the assistant quotes. Two coaches teaching together: write <code>NIKKO x SOLEIL</code>. Put the level in the style, e.g.{" "}
        <code>HIP HOP (BEGINNER)</code>.
      </p>

      <div className="card pad">
        <h2>{editing ? "Edit class" : "Add a class"}</h2>
        <form onSubmit={submit}>
          <div className="grid">
            <div><label htmlFor="coaches">Coach(es)</label><input id="coaches" required value={form.coaches} onChange={set("coaches")} /></div>
            <div><label htmlFor="style">Style and level</label><input id="style" required value={form.style} onChange={set("style")} /></div>
            <div><label htmlFor="piece">Piece / song (optional)</label><input id="piece" value={form.piece ?? ""} onChange={set("piece")} /></div>
            <div><label htmlFor="class_date">Date</label><input id="class_date" type="date" required value={form.class_date} onChange={set("class_date")} /></div>
            <div><label htmlFor="start_time">Start time</label><input id="start_time" type="time" required value={form.start_time} onChange={set("start_time")} /></div>
            <div><label htmlFor="price_php">Price (₱)</label><input id="price_php" inputMode="decimal" required value={form.price_php} onChange={set("price_php")} /></div>
          </div>
          <div className="actions">
            <button className="primary">{editing ? "Save class" : "Add class"}</button>
            {editing && <button type="button" onClick={cancel}>Cancel</button>}
          </div>
        </form>
      </div>

      <h2>Upcoming classes ({rows.length})</h2>
      <div className="card">
        <table>
          <thead>
            <tr><th>When</th><th>Style</th><th>Coach</th><th>Price</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>{r.starts_at ? when(r.starts_at) : "—"}</td>
                <td>{r.style}{r.piece && <span className="muted"> '{r.piece}'</span>}</td>
                <td>{r.coach_raw}</td>
                <td>{peso(r.price_php) ?? "—"}</td>
                <td className="nowrap">
                  <button type="button" onClick={() => edit(r)}>Edit</button>{" "}
                  <button className="danger" type="button" onClick={() => remove(r)}>Remove</button>
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={5} className="muted">{loading ? "Loading…" : "No upcoming classes. Add one above."}</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
