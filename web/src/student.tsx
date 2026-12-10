import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, errorMessage, type Citation, type Info, type Part } from "./api";

type PublicSource = Citation & { body: string };
type Ticket = { id: number; count: number };

export function Student({ info }: { info: Info }) {
  const [question, setQuestion] = useState("");
  const [parts, setParts] = useState<Part[]>([]);
  const [sources, setSources] = useState<Citation[]>([]);
  const [source, setSource] = useState<PublicSource>();
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [sourceError, setSourceError] = useState("");
  const [tickets, setTickets] = useState<Record<string, Ticket>>({});
  const [sending, setSending] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const resultRef = useRef<HTMLElement>(null);
  const sourceRequest = useRef(0);

  useEffect(() => {
    const load = () => api<Citation[]>("/sources").then(setSources)
      .catch((failure) => setSourceError(errorMessage(failure)));
    void load();
    window.addEventListener("focus", load);
    return () => window.removeEventListener("focus", load);
  }, []);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (question.trim().length < 2 || asking) return;
    setAsking(true);
    setError("");
    try {
      const answer = await api<{ parts: Part[] }>("/ask", "POST", { question });
      setParts(answer.parts);
      requestAnimationFrame(() => resultRef.current?.focus({ preventScroll: true }));
      api<Citation[]>("/sources").then(setSources).catch(() => undefined);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setAsking(false);
    }
  }

  async function sendIssue(text: string) {
    if (sending) return;
    setSending(text);
    setError("");
    try {
      const ticket = await api<Ticket>("/issues", "POST", { question: text });
      setTickets((old) => ({ ...old, [text]: ticket }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSending(null);
    }
  }

  async function openSource(id: number) {
    const request = ++sourceRequest.current;
    setSourceError("");
    setSource(undefined);
    try {
      const result = await api<PublicSource>("/sources/" + id);
      if (request === sourceRequest.current) setSource(result);
    } catch (failure) {
      if (request === sourceRequest.current) setSourceError(errorMessage(failure));
    }
  }

  return (
    <main className="student-layout">
      <div>
        <header className="page-heading">
          <p className="eyebrow">{info.course}／學生前台</p>
          <h1>查課程公告</h1>
          <p className="lede">用自己的話提問。查得到就附公告來源，找不到可以送請助教確認。</p>
        </header>
        <form className="question-form" onSubmit={ask}>
          <label htmlFor="question">你的課程問題</label>
          <textarea id="question" ref={inputRef} rows={3} maxLength={500}
            placeholder="例如，期末報告要準備什麼？" value={question}
            onChange={(event) => setQuestion(event.target.value)} required />
          <div className="form-actions">
            <span className="muted">同一句可用問號分開不同問題。</span>
            <button className="primary" type="submit" disabled={asking || question.trim().length < 2}>
              {asking ? "查詢中…" : "查詢公告"} <span aria-hidden="true">→</span>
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
            {parts.map((part) => (
              <article className="answer" key={part.question}>
                <div className="answer-heading">
                  <h3>{part.question}？</h3>
                  <span className={part.source ? "muted" : "accent"}>
                    {part.source ? "找到相關公告" : "未找到依據"}
                  </span>
                </div>
                <p className="passage">{part.answer}</p>
                {part.source ? (
                  <div className="answer-reference">
                    <span>{part.method === "ollama" ? "依來源生成" : "公告摘錄"}</span>
                    <button className="text-button" onClick={() => void openSource(part.source!.id)}>
                      {part.source.reference} · v{part.source.version}
                    </button>
                  </div>
                ) : (
                  tickets[part.question]
                    ? <p className="message" role="status">已送助教確認。公開公告更新後，可回來再查。</p>
                    : <button className="outline" disabled={sending !== null}
                        onClick={() => void sendIssue(part.question)}>
                        {sending === part.question ? "送出中…" : "送助教確認"}
                      </button>
                )}
              </article>
            ))}
          </section>
        )}
      </div>
      <aside className="course-sidebar" aria-label="課程來源">
        <h2 className="section-kicker">已發布的課程資料</h2>
        {sources.length === 0 && <p className="muted">目前沒有可查詢的公告。</p>}
        <ul className="sources-list">
          {sources.map((item) => (
            <li key={item.id}>
              <button type="button" className="source-button" onClick={() => void openSource(item.id)}>
                <span>{item.title}</span><span className="muted">v{item.version} <span aria-hidden="true">↗</span></span>
              </button>
            </li>
          ))}
        </ul>
        {sourceError && <p className="message error" role="alert">{sourceError}</p>}
        {source && (
          <article className="selected-source" aria-label="來源全文" role="region" aria-live="polite">
            <div className="answer-heading">
              <h3>{source.title}</h3>
              <button type="button" className="text-button" onClick={() => setSource(undefined)}>關閉</button>
            </div>
            <p className="muted">{source.reference} · v{source.version}</p>
            <p className="passage">{source.body}</p>
          </article>
        )}
      </aside>
    </main>
  );
}
