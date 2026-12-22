import { useState } from "react";

import { ownerApi, type Coach, type CoachIn } from "../api";
import { FormModal } from "../lib/Modal";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

function CoachForm({ editing, onClose, onSaved }: { editing: Coach | null; onClose: () => void; onSaved: () => void }) {
  const { save } = useOwner();
  const [form, setForm] = useState<CoachIn>({ name: editing?.name ?? "", styles: editing?.styles ?? "", contact: editing?.contact ?? "", bio: editing?.bio ?? "" });
  const set = (k: keyof CoachIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit() {
    const problem = editing
      ? await save(() => ownerApi.saveCoach(editing.id, form), "Coach updated.")
      : await save(() => ownerApi.addCoach(form), `Added ${form.name}.`);
    if (!problem) onSaved();
    return problem;
  }

  return (
    <FormModal title={editing ? "Edit coach" : "Add a coach"} submitLabel={editing ? "Save coach" : "Add coach"} onSubmit={submit} onClose={onClose}>
      <div className="grid two">
        <div><label htmlFor="name">Name</label><input id="name" required value={form.name} onChange={set("name")} /></div>
        <div><label htmlFor="styles">Styles they teach</label><input id="styles" placeholder="Hip hop, open style" value={form.styles ?? ""} onChange={set("styles")} /></div>
        <div className="span-2"><label htmlFor="contact">Contact (only you see this)</label><input id="contact" value={form.contact ?? ""} onChange={set("contact")} /></div>
        <div className="span-2"><label htmlFor="bio">Bio</label><textarea id="bio" rows={5} value={form.bio ?? ""} onChange={set("bio")} /></div>
      </div>
      {!!editing?.upcoming_classes && <p className="muted" style={{ marginTop: 12 }}>A new name also shows on their classes.</p>}
    </FormModal>
  );
}

export function CoachesPage() {
  const { run } = useOwner();
  const { data, loading, reload } = useLoad(ownerApi.coaches);
  const [open, setOpen] = useState<Coach | "new" | null>(null);

  async function remove(c: Coach) {
    if (confirm(`Delete ${c.name}'s profile?`) && (await run(() => ownerApi.removeCoach(c.id), "Coach deleted."))) await reload();
  }

  const rows = data ?? [];
  return (
    <>
      <div className="page-bar">
        <h1>Coaches ({rows.length})</h1>
        <button type="button" className="primary" onClick={() => setOpen("new")}>Add coach</button>
      </div>
      <p className="muted">Pick from these when you add a class. Profiles are for you only: the site shows just the coach's name on their classes.</p>

      <div className="card">
        <table>
          <thead>
            <tr><th>Name</th><th>Styles</th><th>Contact</th><th>Bio</th><th>Upcoming classes</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td><strong>{c.name}</strong></td>
                <td>{c.styles ?? <span className="muted">—</span>}</td>
                <td>{c.contact ?? <span className="muted">—</span>}</td>
                <td className="clip muted">{c.bio ?? "—"}</td>
                <td>{c.upcoming_classes}</td>
                <td className="nowrap">
                  <button type="button" onClick={() => setOpen(c)}>Edit</button>{" "}
                  <button className="danger" type="button" onClick={() => remove(c)}>Delete</button>
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={6} className="muted">{loading ? "Loading…" : "No coaches yet."}</td></tr>}
          </tbody>
        </table>
      </div>

      {open && (
        <CoachForm
          editing={open === "new" ? null : open}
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
