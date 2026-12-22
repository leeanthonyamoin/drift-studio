import { useState, type FormEvent } from "react";

import { ownerApi, type FaqIn, type OwnerFaq } from "../api";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

function FaqCard({ faq, onChanged }: { faq: OwnerFaq; onChanged: () => void }) {
  const { run } = useOwner();
  const [form, setForm] = useState<FaqIn>({ question: faq.question, answer: faq.answer ?? "" });

  async function save(e: FormEvent) {
    e.preventDefault();
    if (await run(() => ownerApi.saveFaq(faq.id, form), "FAQ saved.")) onChanged();
  }

  async function remove() {
    if (confirm("Delete this question?") && (await run(() => ownerApi.deleteFaq(faq.id), "FAQ deleted."))) onChanged();
  }

  return (
    <div className="card pad">
      <form onSubmit={save}>
        <div className="grid wide">
          <div>
            <label htmlFor={`q-${faq.id}`}>
              Question {!faq.verified && <span className="pill handoff">no answer: hands off</span>}
            </label>
            <input id={`q-${faq.id}`} required value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} />
          </div>
          <div>
            <label htmlFor={`a-${faq.id}`}>Answer</label>
            <textarea id={`a-${faq.id}`} value={form.answer ?? ""} onChange={(e) => setForm({ ...form, answer: e.target.value })} />
          </div>
        </div>
        <div className="actions">
          <button className="primary">Save</button>
          <button className="danger" type="button" onClick={remove}>Delete</button>
        </div>
      </form>
    </div>
  );
}

export function FaqsPage() {
  const { run } = useOwner();
  const { data, loading, reload } = useLoad(ownerApi.faqs);
  const [form, setForm] = useState<FaqIn>({ question: "", answer: "" });

  async function add(e: FormEvent) {
    e.preventDefault();
    if (await run(() => ownerApi.addFaq(form), "FAQ added.")) {
      setForm({ question: "", answer: "" });
      await reload();
    }
  }

  const rows = data ?? [];
  return (
    <>
      <h1>FAQ editor</h1>
      <p className="muted">
        Questions the assistant can answer word for word. A question with no answer tells the assistant people ask it, so it passes it to you instead of guessing.
      </p>

      <div className="card pad">
        <h2>Add a question</h2>
        <form onSubmit={add}>
          <div className="grid wide">
            <div><label htmlFor="new-q">Question</label><input id="new-q" required value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} /></div>
            <div><label htmlFor="new-a">Answer (leave empty if unsure)</label><textarea id="new-a" value={form.answer ?? ""} onChange={(e) => setForm({ ...form, answer: e.target.value })} /></div>
          </div>
          <div className="actions"><button className="primary">Add question</button></div>
        </form>
      </div>

      <h2>Questions ({rows.length})</h2>
      {/* key includes the text so a reload after saving resets each card's form */}
      {rows.map((f) => <FaqCard key={`${f.id}:${f.question}:${f.answer ?? ""}`} faq={f} onChanged={reload} />)}
      {!rows.length && <p className="muted">{loading ? "Loading…" : "No questions yet."}</p>}
    </>
  );
}
