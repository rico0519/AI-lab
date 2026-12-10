import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, errorMessage, recordTime, type Citation, type Info, type Part } from "./api";

type RecordDetail = Citation & { body: string };

const outcomes: Record<Part["status"], string> = {
  answered: "找到交接依據",
  unresolved: "未找到依據",
  restricted: "超出查閱範圍",
};

export function Support({ info, customerIds }: { info: Info; customerIds: string[] }) {
  const [question, setQuestion] = useState("");
  const [parts, setParts] = useState<Part[]>([]);
  const [sources, setSources] = useState<Citation[]>();
  const [source, setSource] = useState<RecordDetail>();
  const [asking, setAsking] = useState(false);
  const [loadingSource, setLoadingSource] = useState(false);
  const [error, setError] = useState("");
  const [sourceError, setSourceError] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const resultRef = useRef<HTMLElement>(null);
  const sourceRequest = useRef(0);

  useEffect(() => {
    let active = true;
    const load = () => api<Citation[]>("/sources").then((rows) => {
      if (active) setSources(rows);
    }).catch((failure) => {
      if (active) setSourceError(errorMessage(failure));
    });
    void load();
    window.addEventListener("focus", load);
    return () => {
      active = false;
      window.removeEventListener("focus", load);
    };
  }, []);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (question.trim().length < 2 || asking) return;
    setAsking(true);
    setError("");
    closeSource();
    try {
      const answer = await api<{ parts: Part[] }>("/ask", "POST", { question });
      setParts(answer.parts);
      requestAnimationFrame(() => resultRef.current?.focus({ preventScroll: true }));
      api<Citation[]>("/sources").then(setSources).catch(() => undefined);
    } catch (failure) {
      setParts([]);
      setError(errorMessage(failure));
    } finally {
      setAsking(false);
    }
  }

  async function openSource(id: number) {
    const request = ++sourceRequest.current;
    setSourceError("");
    setSource(undefined);
    setLoadingSource(true);
    try {
      const result = await api<RecordDetail>("/sources/" + id);
      if (request === sourceRequest.current) setSource(result);
    } catch (failure) {
      if (request === sourceRequest.current) setSourceError(errorMessage(failure));
    } finally {
      if (request === sourceRequest.current) setLoadingSource(false);
    }
  }

  function closeSource() {
    sourceRequest.current++;
    setSource(undefined);
    setSourceError("");
    setLoadingSource(false);
  }

  return (
    <div className="support-layout">
      <div>
        <form className="question-form" onSubmit={ask}>
          <label htmlFor="question">客戶案件問題</label>
          <textarea id="question" ref={inputRef} rows={3} maxLength={500}
            placeholder="例如，客戶 C-017 的確認信問題處理到哪了？" value={question}
            onChange={(event) => setQuestion(event.target.value)} required />
          <div className="form-actions">
            <span className="muted">輸入客戶編號與要查的交接事項。</span>
            <button className="primary" type="submit" disabled={asking || question.trim().length < 2}>
              {asking ? "查詢中…" : "查詢案件"} <span aria-hidden="true">→</span>
            </button>
          </div>
        </form>
        {info.examples.length > 0 && (
          <div className="example-list" aria-label="示範問題">
            <span className="eyebrow">示範問題</span>
            {info.examples.map((example) => (
              <button key={example} type="button" className="text-button" onClick={() => {
                setQuestion(example);
                inputRef.current?.focus();
              }}>{example}</button>
            ))}
          </div>
        )}
        {error && <p className="message error" role="alert">{error}</p>}
        {parts.length > 0 && (
          <section ref={resultRef} className="answer-section" tabIndex={-1} aria-label="查詢結果">
            <h2 className="section-kicker">查詢結果</h2>
            {parts.map((part, index) => (
              <article className="answer" key={index}>
                <div className="answer-heading">
                  <h3>{part.question}</h3>
                  <span className={part.source ? "muted" : "accent"}>{outcomes[part.status]}</span>
                </div>
                <p className="passage">{part.answer}</p>
                {part.source && (
                  <div className="answer-reference">
                    <span>{part.method === "ollama" ? "依來源生成" : "工單原文摘錄"}</span>
                    <button className="text-button" onClick={() => void openSource(part.source!.id)}>
                      查看引用 · {part.source.reference} · v{part.source.version}
                    </button>
                  </div>
                )}
              </article>
            ))}
          </section>
        )}
      </div>
      <aside className="case-sidebar" aria-label="可查閱案件">
        <h2 className="section-kicker">可查閱案件</h2>
        <p className="scope-list">{customerIds.length > 0 ? customerIds.join("、") : "目前未配置客戶範圍"}</p>
        {sources?.length === 0 && <p className="empty-note muted">目前沒有已發布的交接紀錄。</p>}
        {sources && sources.length > 0 && (
          <ul className="sources-list">
            {sources.map((item) => (
              <li key={item.id}>
                <button type="button" className="source-button" onClick={() => void openSource(item.id)}>
                  <span>{item.title}<small>{item.ticket_id} · {recordTime(item.record_at)}</small></span>
                  <span className="muted">v{item.version} <span aria-hidden="true">↗</span></span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {loadingSource && <p className="empty-note muted" role="status">讀取工單來源中…</p>}
        {sourceError && <p className="message error" role="alert">{sourceError}</p>}
        {source && (
          <article className="selected-source" aria-label="工單原文" role="region" aria-live="polite">
            <div className="answer-heading">
              <h3>{source.title}</h3>
              <button type="button" className="text-button" onClick={closeSource}>關閉</button>
            </div>
            <p className="muted">{source.customer_id} · {source.ticket_id} · v{source.version}</p>
            <p className="muted">{source.reference} · {recordTime(source.record_at)}</p>
            <p className="passage">{source.body}</p>
          </article>
        )}
      </aside>
    </div>
  );
}
