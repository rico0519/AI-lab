import { useEffect, useState, type FormEvent } from "react";
import {
  api, errorMessage, type Info, type Issue, type Role, type Part, type Source, type Workbench,
} from "./api";

const ROLES: Record<Role, string> = { assistant: "助教", teacher: "老師" };
const STATES = { draft: "待發布", published: "已生效", archived: "舊版" };

type Editor = {
  id?: number;
  issueId?: number;
  sourceId?: number;
  revision?: number;
  title: string;
  prompt: string;
  tags: string;
  body: string;
  reference: string;
};
type Comparison = { current: Part[]; proposed: Part[] };

function emptyEditor(issue?: Issue): Editor {
  return { title: "", prompt: issue?.question.slice(0, 250) ?? "", tags: "", body: "", reference: "", issueId: issue?.id };
}

function editSource(source: Source): Editor {
  return {
    id: source.state === "draft" ? source.id : undefined,
    sourceId: source.state === "published" ? source.id : undefined,
    revision: source.revision,
    title: source.title,
    prompt: source.prompt,
    tags: source.tags.join("、"),
    reference: source.reference,
    body: source.body,
    issueId: source.state === "draft" ? source.issue_id ?? undefined : undefined,
  };
}

export function Admin({ info }: { info: Info }) {
  const [role, setRole] = useState<Role | null>();
  const [loginRole, setLoginRole] = useState<Role>("assistant");
  const [password, setPassword] = useState("");
  const [bench, setBench] = useState<Workbench>();
  const [editor, setEditor] = useState<Editor>();
  const [dirty, setDirty] = useState(false);
  const [comparison, setComparison] = useState<Comparison>();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    api<{ role: Role | null }>("/session").then((result) => setRole(result.role)).catch((failure) => {
      setRole(null);
      setError(errorMessage(failure));
    });
  }, []);

  useEffect(() => {
    if (!role) return;
    let active = true;
    api<Workbench>("/admin/workbench").then((result) => {
      if (active) setBench(result);
    }).catch((failure) => {
      if (active) setError(errorMessage(failure));
    });
    return () => { active = false; };
  }, [role]);

  async function run(operation: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await operation();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  function startEditing(value: Editor | undefined) {
    setEditor(value);
    setDirty(false);
    setComparison(undefined);
    setConfirming(false);
    setMessage("");
    setError("");
  }

  function changeField(field: "title" | "prompt" | "tags" | "body" | "reference", value: string) {
    if (!editor) return;
    setEditor({ ...editor, [field]: value });
    setDirty(true);
    setComparison(undefined);
    setConfirming(false);
  }

  async function login(selected: Role) {
    await run(async () => {
      const result = await api<{ role: Role }>("/session", "POST", { role: selected, password });
      setBench(undefined);
      setPassword("");
      startEditing(undefined);
      setRole(result.role);
    });
  }

  async function logout() {
    await run(async () => {
      await api("/session", "DELETE");
      startEditing(undefined);
      setBench(undefined);
      setRole(null);
    });
  }

  async function reload() {
    setBench(await api<Workbench>("/admin/workbench"));
  }

  function workOn(issue: Issue) {
    const draft = bench?.sources.find((item) => item.id === issue.draft_id);
    startEditing(draft ? editSource(draft) : emptyEditor(issue));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editor) return;
    const payload = {
      title: editor.title,
      prompt: editor.prompt,
      tags: editor.tags.split(/[,，、\n]/).map((tag) => tag.trim()).filter(Boolean),
      body: editor.body,
      reference: editor.reference,
      issue_id: editor.issueId,
      source_id: editor.sourceId,
      revision: editor.revision,
    };
    const path = "/admin/drafts" + (editor.id ? "/" + editor.id : "");
    await run(async () => {
      const draft = await api<Source>(path, editor.id ? "PATCH" : "POST", payload);
      startEditing(editSource(draft));
      setMessage("草稿已儲存。學生重查時仍會使用目前已發布的資料。");
      await reload();
    });
  }

  async function preview() {
    if (!editor?.id || dirty) return;
    const question = bench?.issues.find((issue) => issue.id === editor.issueId)?.question ?? editor.prompt;
    const path = "/admin/drafts/" + editor.id + "/preview";
    await run(async () => {
      setComparison(await api<Comparison>(path, "POST", { question }));
    });
  }

  async function publish() {
    if (!editor?.id || dirty || role !== "teacher") return;
    await run(async () => {
      const result = await api<Source>("/admin/drafts/" + editor.id + "/publish", "POST", {
        revision: editor.revision,
      });
      startEditing(undefined);
      setMessage(result.title + " v" + result.version + " 已發布。學生可以查到這個版本。");
      await reload();
    });
  }

  const open = bench?.issues.filter((issue) => issue.status === "open") ?? [];
  const resolved = bench?.issues.filter((issue) => issue.status === "resolved") ?? [];
  const drafts = bench?.sources.filter((source) => source.state === "draft") ?? [];
  const releases = bench?.sources.filter((source) => source.state !== "draft") ?? [];
  const linkedQuestion = bench?.issues.find((issue) => issue.id === editor?.issueId)?.question;

  return (
    <main>
      <header className="page-heading admin-heading">
        <div>
          <p className="eyebrow">{info.course}／教學後台</p>
          <h1>課程公告工作台</h1>
          <p className="lede">從學生的待答問題整理草稿，由老師確認後發布。</p>
        </div>
        {role && <div className="role-tools">
          <span className="current-role">{ROLES[role]}視角</span>
          <button className="text-button" type="button" disabled={busy} onClick={() => void logout()}>切換身分</button>
        </div>}
      </header>
      {error && <p className="message error" role="alert">{error}</p>}
      {message && <p className="message" role="status">{message}</p>}
      {role === undefined && <p className="muted">正在讀取登入狀態…</p>}
      {role === null && (
        <section className="sign-in" aria-labelledby="sign-in-heading">
          <h2 id="sign-in-heading">{info.demo ? "選擇示範身分" : "登入教學後台"}</h2>
          {info.demo ? (
            <div className="role-options">
              <div>
                <h3>助教</h3><p>檢視待答問題、整理與預覽草稿。</p>
                <button className="primary" disabled={busy} onClick={() => void login("assistant")}>以助教身分進入</button>
              </div>
              <div>
                <h3>老師</h3><p>確認草稿內容，發布正式公告。</p>
                <button className="outline" disabled={busy} onClick={() => void login("teacher")}>以老師身分進入</button>
              </div>
            </div>
          ) : (
            <form className="login-form" onSubmit={(event) => { event.preventDefault(); void login(loginRole); }}>
              <label htmlFor="role">身分</label>
              <select id="role" value={loginRole} onChange={(event) => setLoginRole(event.target.value as Role)}>
                <option value="assistant">助教</option><option value="teacher">老師</option>
              </select>
              <label htmlFor="password">密碼</label>
              <input id="password" type="password" autoComplete="current-password" maxLength={250}
                value={password} onChange={(event) => setPassword(event.target.value)} required />
              <button className="primary" type="submit" disabled={busy}>登入</button>
            </form>
          )}
        </section>
      )}
      {role && !bench && !error && <p className="muted">正在讀取待答問題與資料…</p>}
      {role && bench && (
        <>
          <div className="workbench">
            <div className="workbench-index">
              <section aria-labelledby="issue-heading">
                <div className="section-heading">
                  <h2 id="issue-heading">待答問題 <span>{open.length}</span></h2>
                  <button className="text-button" type="button" onClick={() => void run(reload)} disabled={busy}>重新整理</button>
                </div>
                {open.length === 0 && <p className="muted">尚未收到待答問題。</p>}
                <ul className="queue">
                  {open.map((issue) => (
                    <li key={issue.id}>
                      <button className="queue-row" type="button" disabled={busy}
                        aria-current={editor?.issueId === issue.id ? "true" : undefined}
                        onClick={() => workOn(issue)}>
                        <span><strong>{issue.question}？</strong><small>收到 {issue.count} 次 · {issue.draft_id ? "草稿待確認" : "待整理"}</small></span>
                        <span className="accent" aria-hidden="true">→</span>
                      </button>
                    </li>
                  ))}
                </ul>
                {resolved.length > 0 && <details className="resolved">
                  <summary>已處理 {resolved.length} 題</summary>
                  <ul>{resolved.map((issue) => <li key={issue.id}>{issue.question}？</li>)}</ul>
                </details>}
              </section>
              <section aria-labelledby="draft-heading">
                <div className="section-heading">
                  <h2 id="draft-heading">待發布草稿 <span>{drafts.length}</span></h2>
                  <button className="text-button" disabled={busy} onClick={() => startEditing(emptyEditor())}>新增草稿</button>
                </div>
                {drafts.length === 0 && <p className="muted">目前沒有草稿。</p>}
                <ul className="queue">
                  {drafts.map((draft) => (
                    <li key={draft.id}>
                      <button className="queue-row" type="button" disabled={busy}
                        aria-current={editor?.id === draft.id ? "true" : undefined}
                        onClick={() => startEditing(editSource(draft))}>
                        <span><strong>{draft.title}</strong><small>預定版本 v{draft.version}</small></span>
                        <span className="accent" aria-hidden="true">→</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
            <section className="editor" aria-labelledby="editor-heading">
              {editor ? (
                <>
                  <h2 id="editor-heading">{editor.id ? "審閱草稿" : "撰寫草稿"}</h2>
                  {linkedQuestion && <p className="linked-question">學生提問　{linkedQuestion}？</p>}
                  <form onSubmit={save} className="editor-form">
                    <div className="editor-grid">
                      <label>公告標題
                        <input value={editor.title} onChange={(event) => changeField("title", event.target.value)}
                          placeholder="期末專題繳交方式" minLength={2} maxLength={100} required />
                      </label>
                      <label>來源名稱
                        <input value={editor.reference} onChange={(event) => changeField("reference", event.target.value)}
                          placeholder="示範課程公告 §4 繳交方式" minLength={2} maxLength={160} required />
                      </label>
                    </div>
                    <label>適用問題
                      <input value={editor.prompt} onChange={(event) => changeField("prompt", event.target.value)}
                        minLength={2} maxLength={250} required />
                    </label>
                    <label>搜尋詞 <span className="muted">以頓號分隔</span>
                      <input value={editor.tags} onChange={(event) => changeField("tags", event.target.value)}
                        placeholder="上傳、繳交、交到哪裡" maxLength={450} required />
                    </label>
                    <label>正式公告內容
                      <textarea rows={4} value={editor.body} onChange={(event) => changeField("body", event.target.value)}
                        minLength={5} maxLength={3000} required />
                    </label>
                    <div className="editor-actions">
                      <button className="primary" type="submit" disabled={busy || (!!editor.id && !dirty)}>儲存草稿</button>
                      {editor.id && <button className="outline" type="button" disabled={busy || dirty}
                        onClick={() => void preview()}>預覽發布前後</button>}
                    </div>
                  </form>
                  {comparison && (
                    <div className="comparison" aria-label="發布前後預覽">
                      <div><h3>現在的查詢結果</h3>
                        {comparison.current.map((part) => <p key={part.question}>{part.answer}</p>)}
                      </div>
                      <div><h3>發布後的預覽</h3>
                        {comparison.proposed.map((part) => <p key={part.question}>{part.answer}</p>)}
                      </div>
                    </div>
                  )}
                  {editor.id && role === "teacher" && (
                    <div className="approval">
                      {confirming ? (
                        <>
                          <p>確認將這份公告開放給學生查詢？</p>
                          <button className="primary" type="button" disabled={busy}
                            onClick={() => void publish()}>確認發布</button>
                          <button className="text-button" type="button" disabled={busy}
                            onClick={() => setConfirming(false)}>取消</button>
                        </>
                      ) : (
                        <button className="primary" type="button" disabled={busy || dirty || !comparison}
                          onClick={() => setConfirming(true)}>發布正式公告</button>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="editor-empty">
                  <h2 id="editor-heading">公告內容</h2>
                  <p className="muted">選一題待答問題開始，或開啟已儲存的草稿。</p>
                </div>
              )}
            </section>
          </div>
          <section className="releases" aria-labelledby="release-heading">
            <div className="section-heading"><h2 id="release-heading">課程資料版本</h2></div>
            {releases.length === 0 && <p className="muted">目前沒有發布紀錄。</p>}
            {releases.length > 0 && <table>
              <thead><tr><th scope="col">公告來源</th><th scope="col">版本</th><th scope="col">狀態</th><th scope="col">操作</th></tr></thead>
              <tbody>{releases.map((source) => (
                <tr key={source.id}>
                  <th scope="row">{source.title}<small>{source.reference}</small></th>
                  <td>v{source.version}</td>
                  <td>{STATES[source.state]}</td>
                  <td>{source.state === "published" && <button className="text-button" type="button" disabled={busy}
                    onClick={() => startEditing(editSource(source))}>撰寫新版</button>}</td>
                </tr>
              ))}</tbody>
            </table>}
          </section>
        </>
      )}
    </main>
  );
}
