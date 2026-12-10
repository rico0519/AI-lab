import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessage, recordTime, roleNames, type AdminRole, type AgentRole, type Part,
  type Source, type Workbench } from "./api";

const states = { draft: "待發布", published: "現行", archived: "已封存" };
type Comparison = { current: Part[]; proposed: Part[] };
type Editor = {
  source: Source;
  title: string;
  prompt: string;
  tags: string;
  body: string;
  reference: string;
  recordAt: string;
};

function taipeiNow() {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Taipei",
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
  }).format(new Date()).replace(" ", "T");
}

function editSource(source: Source): Editor {
  return {
    source,
    title: source.title,
    prompt: source.prompt,
    tags: source.tags.join("、"),
    body: source.body,
    reference: source.reference,
    recordAt: source.state === "draft" ? source.record_at : taipeiNow(),
  };
}

function Access({
  customers, grants, busy, onSave,
}: Pick<Workbench, "customers" | "grants"> & {
  busy: boolean;
  onSave: (role: AgentRole, customerIds: string[]) => Promise<boolean>;
}) {
  const [selection, setSelection] = useState<Partial<Record<AgentRole, string[]>>>({});

  function toggle(role: AgentRole, current: string[], id: string) {
    const next = current.includes(id) ? current.filter((item) => item !== id) : [...current, id];
    setSelection((previous) => ({ ...previous, [role]: next }));
  }

  async function apply(role: AgentRole, customerIds: string[]) {
    if (await onSave(role, customerIds)) {
      setSelection((previous) => ({ ...previous, [role]: undefined }));
    }
  }

  return (
    <section className="access-section" aria-labelledby="access-heading">
      <div className="section-heading">
        <h2 id="access-heading">客戶查閱權限</h2>
      </div>
      <p className="empty-note muted">勾選各客服可查閱的客戶。儲存後即套用於問答與工單來源。</p>
      <div className="table-scroll">
        <table aria-label="客服查閱權限">
          <thead><tr>
            <th scope="col">客服身分</th>
            {customers.map((item) => <th key={item.id} scope="col">{item.id}<small>{item.label}</small></th>)}
            <th scope="col">操作</th>
          </tr></thead>
          <tbody>
            {grants.map((grant) => {
              const selected = selection[grant.role] ?? grant.customer_ids;
              const changed = selected.length !== grant.customer_ids.length ||
                selected.some((id) => !grant.customer_ids.includes(id));
              return (
                <tr key={grant.role}>
                  <th scope="row">{roleNames[grant.role]}</th>
                  {customers.map((item) => (
                    <td key={item.id}>
                      <input type="checkbox" checked={selected.includes(item.id)} disabled={busy}
                        aria-label={roleNames[grant.role] + " 可查閱 " + item.id}
                        onChange={() => toggle(grant.role, selected, item.id)} />
                    </td>
                  ))}
                  <td>
                    <button className="outline" type="button" disabled={busy || !changed}
                      aria-label={"儲存 " + roleNames[grant.role] + " 權限"}
                      onClick={() => void apply(grant.role, selected)}>儲存權限</button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Admin({ role }: { role: AdminRole }) {
  const [bench, setBench] = useState<Workbench>();
  const [editor, setEditor] = useState<Editor>();
  const [dirty, setDirty] = useState(false);
  const [comparison, setComparison] = useState<Comparison>();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    api<Workbench>("/admin/workbench").then((result) => {
      if (active) setBench(result);
    }).catch((failure) => {
      if (active) setError(errorMessage(failure));
    });
    return () => { active = false; };
  }, []);

  async function run(operation: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await operation();
      return true;
    } catch (failure) {
      setError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  function select(source?: Source) {
    setEditor(source ? editSource(source) : undefined);
    setDirty(false);
    setComparison(undefined);
    setConfirming(false);
    setMessage("");
    setError("");
  }

  function changeField(field: Exclude<keyof Editor, "source">, value: string) {
    if (!editor) return;
    setEditor({ ...editor, [field]: value });
    setDirty(true);
    setComparison(undefined);
    setConfirming(false);
  }

  async function reload() {
    setBench(await api<Workbench>("/admin/workbench"));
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
      record_at: editor.recordAt,
    };
    const draft = editor.source.state === "draft";
    await run(async () => {
      const result = draft
        ? await api<Source>("/admin/drafts/" + editor.source.id, "PATCH",
            { ...payload, revision: editor.source.revision })
        : await api<Source>("/admin/drafts", "POST", { ...payload, source_id: editor.source.id });
      select(result);
      setMessage("草稿已儲存。核對預覽後即可發布。");
      await reload();
    });
  }

  async function preview() {
    if (!editor || editor.source.state !== "draft" || dirty) return;
    await run(async () => {
      const result = await api<Comparison>("/admin/drafts/" + editor.source.id + "/preview", "POST",
        { question: editor.prompt });
      setComparison(result);
    });
  }

  async function publish() {
    if (!editor || editor.source.state !== "draft" || dirty || !comparison) return;
    await run(async () => {
      const result = await api<Source>("/admin/drafts/" + editor.source.id + "/publish", "POST",
        { revision: editor.source.revision });
      select();
      setMessage(result.ticket_id + " v" + result.version + " 已發布。客服現在可以查到更新的交接紀錄。");
      await reload();
    });
  }

  async function saveAccess(agent: AgentRole, customerIds: string[]) {
    return run(async () => {
      await api("/admin/access/" + agent, "PUT", { customer_ids: customerIds });
      await reload();
      setMessage(roleNames[agent] + "的查閱範圍已更新。");
    });
  }

  const drafts = bench?.sources.filter((source) => source.state === "draft") ?? [];
  const releases = bench?.sources.filter((source) => source.state !== "draft") ?? [];
  const readyDraft = editor?.source.state === "draft";

  return (
    <>
      {error && <p className="message error" role="alert">{error}</p>}
      {message && <p className="message" role="status">{message}</p>}
      {!bench && !error && <p className="muted" role="status">正在讀取管理資料…</p>}
      {role === "it" && bench && (
        <Access {...bench} busy={busy} onSave={saveAccess} />
      )}
      {role === "supervisor" && bench && (
        <>
          <div className="workbench">
            <div className="workbench-index">
              <section aria-labelledby="draft-heading">
                <div className="section-heading">
                  <h2 id="draft-heading">待發布草稿 <span>{drafts.length}</span></h2>
                  <button className="text-button" type="button" disabled={busy}
                    onClick={() => void run(reload)}>重新整理</button>
                </div>
                {drafts.length === 0 && <p className="muted">目前沒有草稿。</p>}
                <ul className="queue">
                  {drafts.map((draft) => (
                    <li key={draft.id}>
                      <button className="queue-row" type="button" disabled={busy}
                        aria-current={editor?.source.id === draft.id ? "true" : undefined}
                        onClick={() => select(draft)}>
                        <span><strong>{draft.title}</strong><small>
                          {draft.customer_id} · {draft.ticket_id} · v{draft.version}
                        </small></span>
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
                  <h2 id="editor-heading">{readyDraft ? "審閱交接草稿" : "建立更新草稿"}</h2>
                  <p className="linked-question">{editor.source.customer_id} · {editor.source.ticket_id}</p>
                  <form onSubmit={save} className="editor-form">
                    <div className="editor-grid">
                      <label>紀錄標題
                        <input value={editor.title} onChange={(event) => changeField("title", event.target.value)}
                          minLength={2} maxLength={100} required />
                      </label>
                      <label>紀錄時間
                        <input type="datetime-local" value={recordTime(editor.recordAt).replace(" ", "T")}
                          onChange={(event) => changeField("recordAt", event.target.value)} required />
                      </label>
                    </div>
                    <label>引用來源
                      <input value={editor.reference} onChange={(event) => changeField("reference", event.target.value)}
                        minLength={2} maxLength={160} required />
                    </label>
                    <label>預覽提問
                      <input value={editor.prompt} onChange={(event) => changeField("prompt", event.target.value)}
                        minLength={2} maxLength={250} required />
                    </label>
                    <label>搜尋詞 <span className="muted">以頓號分隔</span>
                      <input value={editor.tags} onChange={(event) => changeField("tags", event.target.value)}
                        maxLength={450} required />
                    </label>
                    <label>交接原文
                      <textarea rows={4} value={editor.body} onChange={(event) => changeField("body", event.target.value)}
                        minLength={5} maxLength={3000} required />
                    </label>
                    <div className="editor-actions">
                      <button className="primary" type="submit" disabled={busy || (readyDraft && !dirty)}>儲存草稿</button>
                      {readyDraft && <button className="outline" type="button" disabled={busy || dirty}
                        onClick={() => void preview()}>預覽發布前後</button>}
                    </div>
                  </form>
                  {comparison && (
                    <div className="comparison" aria-label="發布前後預覽" role="region" aria-live="polite">
                      <div><h3>目前的查詢結果</h3>
                        {comparison.current.map((part, index) => <p key={index}>{part.answer}</p>)}
                      </div>
                      <div><h3>發布後的預覽</h3>
                        {comparison.proposed.map((part, index) => <p key={index}>{part.answer}</p>)}
                      </div>
                    </div>
                  )}
                  {readyDraft && (
                    <div className="approval">
                      {confirming ? (
                        <>
                          <p>發布後，授權客服將查到這份交接紀錄。</p>
                          <button className="primary" type="button" disabled={busy}
                            onClick={() => void publish()}>確認發布</button>
                          <button className="text-button" type="button" disabled={busy}
                            onClick={() => setConfirming(false)}>取消</button>
                        </>
                      ) : (
                        <button className="primary" type="button" disabled={busy || dirty || !comparison}
                          onClick={() => setConfirming(true)}>發布交接紀錄</button>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="editor-empty">
                  <h2 id="editor-heading">交接內容</h2>
                  <p className="muted">開啟既有草稿，或從現行紀錄建立更新草稿。</p>
                </div>
              )}
            </section>
          </div>
          <section className="releases" aria-labelledby="release-heading">
            <div className="section-heading"><h2 id="release-heading">交接版本</h2></div>
            {releases.length === 0 && <p className="muted">目前沒有發布紀錄。</p>}
            {releases.length > 0 && (
              <div className="table-scroll">
                <table aria-label="交接版本">
                  <thead><tr>
                    <th scope="col">工單紀錄</th><th scope="col">版本</th><th scope="col">狀態</th><th scope="col">操作</th>
                  </tr></thead>
                  <tbody>{releases.map((source) => {
                    const draft = drafts.find((item) =>
                      item.customer_id === source.customer_id && item.ticket_id === source.ticket_id);
                    return (
                      <tr key={source.id}>
                        <th scope="row">{source.title}<small>{source.customer_id} · {source.ticket_id} · {recordTime(source.record_at)}</small></th>
                        <td>v{source.version}</td>
                        <td>{states[source.state]}</td>
                        <td>{source.state === "published" && (
                          <button className="text-button" type="button" disabled={busy}
                            onClick={() => select(draft ?? source)}>{draft ? "開啟草稿" : "新增草稿"}</button>
                        )}</td>
                      </tr>
                    );
                  })}</tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
