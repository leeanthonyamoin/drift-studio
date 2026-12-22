import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";

/** A pop-up over the page, using the browser's own <dialog>: it traps focus and closes on Esc. */
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current!;
    if (!dialog.open) dialog.showModal();
    return () => dialog.close(); // hands focus back to the button that opened it
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="modal-head">
        <h2 id={titleId}>{title}</h2>
        <button type="button" className="modal-x" aria-label="Close" onClick={onClose}>
          ×
        </button>
      </div>
      {children}
    </dialog>
  );
}

type FormModalProps = {
  title: string;
  submitLabel: string;
  /** Save, and return the message to show when it didn't work (null = saved). */
  onSubmit: () => Promise<string | null>;
  onClose: () => void;
  buttonClass?: { submit: string; cancel?: string };
  children: ReactNode;
};

/** A form in a pop-up. Errors show inside it, so nothing typed is lost. The caller closes it after saving. */
export function FormModal({ title, submitLabel, onSubmit, onClose, buttonClass = { submit: "primary" }, children }: FormModalProps) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    const problem = await onSubmit();
    setBusy(false);
    setError(problem);
  }

  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit}>
        {error && (
          <p className="modal-error" role="alert">
            {error}
          </p>
        )}
        {children}
        <div className="modal-actions">
          <button type="button" className={buttonClass.cancel} onClick={onClose}>
            Cancel
          </button>
          <button className={buttonClass.submit} disabled={busy}>
            {busy ? "Saving…" : submitLabel}
          </button>
        </div>
      </form>
    </Modal>
  );
}
