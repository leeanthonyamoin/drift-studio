import { publicApi } from "../api";
import { CHAT_ENABLED } from "../lib/chat";
import { useLoad } from "../lib/useLoad";
import { Icon } from "./Icon";
import { AskButton, LoadError, PageHead } from "./SiteLayout";

export function FaqsPage() {
  const { data, error } = useLoad(publicApi.faqs);
  return (
    <main id="main" className="page">
      <PageHead pageKey="faqs" />
      {error && <LoadError message={error.message} />}
      {data && (
        <>
          <section className="panel">
            {data.answered.length ? (
              <div className="faq-list">
                {data.answered.map((f, i) => (
                  <details className="faq" key={f.id} open={i === 0}>
                    <summary>
                      {f.question}
                      <Icon name="chevron" size={20} className="icon faq-chev" />
                    </summary>
                    <p>{f.answer}</p>
                  </details>
                ))}
              </div>
            ) : (
              <p className="muted">No answers have been published yet.</p>
            )}
          </section>

          {!!data.waiting.length && (
            <section className="panel">
              <h2>Waiting for the studio's answer</h2>
              {CHAT_ENABLED && <p className="muted">The assistant won't guess these. It passes them to the studio instead.</p>}
              <ul className="waiting" role="list">
                {data.waiting.map((f) => (
                  <li key={f.id}>
                    <span>{f.question}</span>
                    <AskButton className="btn ghost small" text={f.question}>
                      Ask
                    </AskButton>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </main>
  );
}
