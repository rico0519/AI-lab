import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { AudioLines, BookOpen, Check, ChevronRight, Clock3, FileAudio, FileText,
  Headphones, LockKeyhole, Plus, RotateCw, UploadCloud, X } from "lucide-react";
import { message, request, stamp, type Course, type Edit, type EditableClip, type Health, type ManagedLecture } from "./api";

const STATUS: Record<ManagedLecture["status"], string> = {
  queued: "等待轉錄", processing: "轉錄中", ready: "處理完成", failed: "處理失敗",
};

function Review({ lecture, accessKey, close }: { lecture: ManagedLecture; accessKey: string; close: () => void }) {
  const [clips, setClips] = useState<EditableClip[]>([]);
  const [edits, setEdits] = useState<Edit[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [issue, setIssue] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState<string>();
  const [audioSource, setAudioSource] = useState("");
  const pendingSeek = useRef<number | null>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const audioRequest = useRef<AbortController>(null);

  const reload = useCallback(async (signal?: AbortSignal) => {
    const id = lecture.id;
    const [segments, history] = await Promise.all([
      request<EditableClip[]>("/admin/lectures/" + id + "/segments", { signal }, accessKey),
      request<Edit[]>("/admin/lectures/" + id + "/edits", { signal }, accessKey),
    ]);
    if (signal?.aborted) return;
    setClips(segments);
    setEdits(history);
    setDrafts({});
  }, [lecture.id, accessKey]);

  useEffect(() => {
    const controller = new AbortController();
    void reload(controller.signal).catch((error) => {
      if (!controller.signal.aborted) setIssue(message(error));
    });
    return () => {
      controller.abort();
      audioRequest.current?.abort();
    };
  }, [reload]);
  useEffect(() => () => {
    if (audioSource.startsWith("blob:")) URL.revokeObjectURL(audioSource);
  }, [audioSource]);

  async function save(clip: EditableClip) {
    setSaving(clip.id);
    setIssue("");
    setNotice("");
    try {
      const result = await request<Pick<EditableClip, "id" | "text" | "revision">>(
        "/admin/segments/" + encodeURIComponent(clip.id),
        { method: "PATCH", body: JSON.stringify({ revision: clip.revision, text: drafts[clip.id] }) },
        accessKey,
      );
      setClips((current) => current.map((item) => item.id === clip.id ? { ...item, ...result } : item));
      setDrafts((current) => {
        const next = { ...current };
        delete next[clip.id];
        return next;
      });
      setNotice("逐字稿已更新，搜尋會使用這個版本。");
      setEdits(await request<Edit[]>("/admin/lectures/" + lecture.id + "/edits", {}, accessKey));
    } catch (error) {
      setIssue(message(error));
    } finally {
      setSaving(undefined);
    }
  }

  function seek() {
    if (audio.current && pendingSeek.current !== null) {
      audio.current.currentTime = pendingSeek.current / 1000;
      pendingSeek.current = null;
      void audio.current.play().catch(() => {});
    }
  }

  async function listen(time: number) {
    pendingSeek.current = time;
    if (audioSource) {
      if (audio.current && audio.current.readyState >= 1) seek();
      return;
    }
    const path = "/api/admin/lectures/" + lecture.id + "/audio";
    if (!accessKey) {
      setAudioSource(path);
      return;
    }
    audioRequest.current?.abort();
    const controller = new AbortController();
    audioRequest.current = controller;
    try {
      const response = await fetch(path, {
        headers: { Authorization: "Bearer " + accessKey }, signal: controller.signal,
      });
      if (!response.ok) throw new Error("無法載入原音。");
      const blob = await response.blob();
      if (!controller.signal.aborted) setAudioSource(URL.createObjectURL(blob));
    } catch (error) {
      if (!controller.signal.aborted) setIssue(message(error));
    }
  }

  return <section className="panel review" aria-label="逐字稿校訂">
    <header className="section-header">
      <div><div className="section-icon"><FileText size={17} /> 逐字稿校訂</div><h2>{lecture.title}</h2></div>
      <button className="icon-button" onClick={close} aria-label="關閉校訂"><X size={20} /></button>
    </header>
    <div className="review-intro">點時間戳核對原音。儲存會更新查詢使用的文字與向量。</div>
    {audioSource && <audio ref={audio} controls src={audioSource} onLoadedMetadata={seek} aria-label="校訂原音" />}
    {issue && <div className="error" role="alert">{issue} <button className="text-button" onClick={() => {
      setIssue("");
      void reload().catch((error) => setIssue(message(error)));
    }}>重新載入</button></div>}
    {notice && <div className="notice" role="status"><Check size={15} /> {notice}</div>}
    <div className="edit-list">
      {clips.map((clip) => <article key={clip.id} className="edit">
        <header><button className="timestamp" onClick={() => void listen(clip.start_ms)}>
          <Headphones size={13} /> {stamp(clip.start_ms)}–{stamp(clip.end_ms)}
        </button><small>版本 {clip.revision}</small></header>
        <textarea aria-label={"逐字稿 " + stamp(clip.start_ms)} rows={3}
          value={drafts[clip.id] ?? clip.text} maxLength={4000}
          onChange={(event) => setDrafts((current) => ({ ...current, [clip.id]: event.target.value }))} />
        {drafts[clip.id] !== undefined && drafts[clip.id] !== clip.text && <button type="button"
          className="primary small" disabled={!!saving || !drafts[clip.id].trim()} onClick={() => void save(clip)}>
          {saving === clip.id ? "儲存中…" : "儲存校正"}
        </button>}
      </article>)}
    </div>
    {edits.length > 0 && <details className="history"><summary>校正紀錄（{edits.length}）</summary>
      <ul>{edits.map((edit) => <li key={edit.id}>
        <small>版本 {edit.revision} · {new Date(edit.created_at).toLocaleString("zh-TW")}</small>
        <del>{edit.old_text}</del><ins>{edit.new_text}</ins>
      </li>)}</ul>
    </details>}
  </section>;
}

export function Admin({ health }: { health?: Health }) {
  const [accessKey, setAccessKey] = useState(() => sessionStorage.getItem("listenlab.admin") ?? "");
  const [keyDraft, setKeyDraft] = useState("");
  const [courses, setCourses] = useState<Course[]>([]);
  const [lectures, setLectures] = useState<ManagedLecture[]>([]);
  const [course, setCourse] = useState("neural-networks");
  const [file, setFile] = useState<File>();
  const [title, setTitle] = useState("");
  const [language, setLanguage] = useState("zh");
  const [courseDraft, setCourseDraft] = useState("");
  const [addingCourse, setAddingCourse] = useState(false);
  const [active, setActive] = useState<ManagedLecture>();
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [locked, setLocked] = useState(false);
  const [issue, setIssue] = useState("");
  const [confirm, setConfirm] = useState<ManagedLecture>();
  const [notice, setNotice] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const fileInput = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await request<ManagedLecture[]>("/admin/lectures", { signal }, accessKey);
      if (!signal?.aborted) {
        setLectures(list);
        setLocked(false);
      }
    } catch (error) {
      if (!signal?.aborted) {
        setIssue(message(error));
        if (message(error).includes("管理金鑰")) setLocked(true);
      }
    }
  }, [accessKey]);

  const fetchCourses = useCallback((signal?: AbortSignal) =>
    request<Course[]>("/courses", { signal }).then(setCourses).catch((error) => {
      if (!signal?.aborted) setIssue(message(error));
    }), []);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    void fetchCourses(controller.signal);
    return () => controller.abort();
  }, [refresh, fetchCourses]);

  const inProgress = lectures.filter((item) => ["queued", "processing"].includes(item.status)).length;
  useEffect(() => {
    if (!inProgress) return;
    const controller = new AbortController();
    const timer = window.setInterval(() => void refresh(controller.signal), 1500);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [inProgress, refresh]);

  function choose(selected?: File) {
    if (!selected) return;
    setIssue("");
    setFile(selected);
    if (!title) setTitle(selected.name.replace(/\.[^.]+$/, ""));
  }

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file || !title.trim()) return;
    setBusy(true);
    setIssue("");
    setNotice("");
    const body = new FormData();
    body.set("audio", file);
    body.set("title", title.trim());
    body.set("course_id", course);
    body.set("language", language);
    try {
      await request("/admin/lectures", { method: "POST", body }, accessKey);
      setFile(undefined);
      setTitle("");
      setNotice("已加入轉錄佇列。完成校稿後可發布。");
      if (fileInput.current) fileInput.current.value = "";
      await refresh();
    } catch (error) {
      setIssue(message(error));
    } finally {
      setBusy(false);
    }
  }

  async function createCourse(event: FormEvent) {
    event.preventDefault();
    if (!courseDraft.trim()) return;
    try {
      const created = await request<Course>("/admin/courses", {
        method: "POST", body: JSON.stringify({ title: courseDraft.trim() }),
      }, accessKey);
      setCourseDraft("");
      setAddingCourse(false);
      await fetchCourses();
      setCourse(created.id);
    } catch (error) {
      setIssue(message(error));
    }
  }

  async function mutate(item: ManagedLecture, action: "publish" | "retry") {
    setBusy(true);
    setIssue("");
    setNotice("");
    try {
      if (action === "publish") {
        await request("/admin/lectures/" + item.id + "/publication", {
          method: "PATCH", body: JSON.stringify({ published: !item.published }),
        }, accessKey);
        setNotice(item.published ? "錄音已下架。" : "錄音已發布到這門課。");
      } else {
        await request("/admin/lectures/" + item.id + "/retry", { method: "POST" }, accessKey);
        setNotice("錄音已重新加入佇列。");
      }
      setConfirm(undefined);
      await refresh();
    } catch (error) {
      setIssue(message(error));
    } finally {
      setBusy(false);
    }
  }

  if (locked || (health?.admin_key_required && !accessKey)) return <main className="container">
    <section className="panel key-panel">
      <div className="recording-icon"><LockKeyhole size={21} /></div><h1>管理員金鑰</h1>
      {issue && <p className="error" role="alert">{issue}</p>}
      <form onSubmit={(event) => {
        event.preventDefault();
        sessionStorage.setItem("listenlab.admin", keyDraft);
        setIssue("");
        setAccessKey(keyDraft);
      }}>
        <label>管理金鑰<input type="password" autoComplete="current-password"
          value={keyDraft} onChange={(event) => setKeyDraft(event.target.value)} required /></label>
        <button type="submit" className="primary">進入管理</button>
      </form>
    </section>
  </main>;

  const visible = lectures.filter((item) => statusFilter === "all"
    || (statusFilter === "published" ? item.published : !item.published));

  return <main className="container admin">
    <header className="admin-title">
      <div><div className="eyebrow"><AudioLines size={17} /> 錄音管理</div>
      <h1>課程錄音工作台</h1><p>上傳音檔、校正逐字稿，確認分享權限後發布。</p></div>
      <button className="outline" onClick={() => setAddingCourse(!addingCourse)}><Plus size={16} /> 新增課程</button>
    </header>
    {addingCourse && <form className="panel add-course" onSubmit={createCourse}>
      <label>課程名稱<input value={courseDraft} maxLength={100} required
        onChange={(event) => setCourseDraft(event.target.value)} /></label>
      <button type="submit" className="primary small">建立課程</button>
    </form>}
    <div className="metrics">
      <div><BookOpen size={19} /><strong>{courses.length}</strong><span>課程</span></div>
      <div><AudioLines size={19} /><strong>{lectures.filter((item) => item.published).length}</strong><span>已發布</span></div>
      <div><Clock3 size={19} /><strong>{inProgress}</strong><span>等待或轉錄中</span></div>
    </div>
    {issue && <p className="error" role="alert">{issue}</p>}
    {notice && <p className="notice" role="status"><Check size={16} /> {notice}</p>}
    <div className="admin-grid">
      <section className="panel upload">
        <header className="section-icon"><UploadCloud size={19} /> 上傳錄音</header>
        {health && !health.whisper && <p className="error">請先安裝 Whisper 模型與 FFmpeg。</p>}
        <form onSubmit={upload}>
          <button type="button" className={"dropzone " + (dragging ? "dragging" : "")}
            onClick={() => fileInput.current?.click()}
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              choose(event.dataTransfer.files[0]);
            }}>
            <FileAudio size={25} /><strong>{file?.name ?? "選擇音檔或拖曳到這裡"}</strong>
            <small>{file ? (file.size / 1024 / 1024).toFixed(1) + " MB" : "MP3、WAV、M4A 等 · 200 MB 以內"}</small>
          </button>
          <input ref={fileInput} type="file" hidden accept=".wav,.mp3,.m4a,.ogg,.flac,.webm,.mp4"
            aria-label="音檔" onChange={(event) => choose(event.target.files?.[0])} />
          <label>錄音標題<input value={title} onChange={(event) => setTitle(event.target.value)}
            maxLength={120} placeholder="例如：第 6 週 · 正則化" required /></label>
          <label>課程<select value={course} onChange={(event) => setCourse(event.target.value)}>
            {courses.map((item) => <option value={item.id} key={item.id}>{item.title}</option>)}
          </select></label>
          <label>語言<select value={language} onChange={(event) => setLanguage(event.target.value)}>
            <option value="zh">中文</option><option value="en">英文</option><option value="auto">自動偵測</option>
          </select></label>
          <button type="submit" className="primary" disabled={!file || !title.trim() || busy}>
            <UploadCloud size={17} /> 加入轉錄佇列
          </button>
        </form>
      </section>
      <section className="panel queue">
        <header className="section-header"><h2>錄音列表</h2>
          <label><span className="sr-only">錄音篩選</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="all">所有狀態</option><option value="published">已發布</option><option value="draft">草稿</option>
          </select></label>
        </header>
        {!visible.length && <div className="empty"><FileAudio size={26} /><strong>沒有符合的錄音</strong></div>}
        <div className="queue-list">
          {visible.map((item) => <article key={item.id} className="queue-row">
            <div className="queue-info">
              <div className="row-title"><span className="recording-icon"><AudioLines size={18} /></span>
              <div><strong>{item.title}</strong><small>{item.course_title} {item.duration_ms > 0 && " · " + stamp(item.duration_ms)}</small></div></div>
              <span className={"status " + item.status}>{item.published ? "已發布" : item.status === "ready" ? "草稿" : STATUS[item.status]}</span>
            </div>
            {item.status === "processing" && <progress aria-label="目前轉錄進度" max="100" value={item.progress} />}
            {item.error && <p className="error">{item.error}</p>}
            <div className="row-actions">
              {item.status === "failed" && <button className="outline small" disabled={busy} onClick={() => void mutate(item, "retry")}>
                <RotateCw size={15} /> 重試
              </button>}
              {item.status === "ready" && <>
                <button className="outline small" onClick={() => setConfirm(item)}>{item.published ? "下架" : "發布"}</button>
                <button className="text-button" onClick={() => setActive(item)}>
                  校訂 {item.segment_count} 段 <ChevronRight size={16} />
                </button>
              </>}
            </div>
          </article>)}
        </div>
      </section>
    </div>
    {active && <Review key={active.id} lecture={active} accessKey={accessKey} close={() => setActive(undefined)} />}
    {confirm && <div className="modal-backdrop" onClick={() => { if (!busy) setConfirm(undefined); }}>
      <section className="panel confirm" role="dialog" aria-label={confirm.published ? "確認下架" : "確認發布"}
        aria-modal="true" onClick={(event) => event.stopPropagation()}>
        <h2>{confirm.published ? "下架錄音？" : "發布前請確認"}</h2>
        <p>{confirm.published ? "下架後，學生頁會移除這份錄音與逐字稿。" :
          "請確認你有權分享這份錄音及逐字稿。確認後，它們會出現在學生頁。"}</p>
        {issue && <div className="error" role="alert">{issue}</div>}
        <div className="row-actions">
          <button className="outline" autoFocus disabled={busy} onClick={() => setConfirm(undefined)}>取消</button>
          <button className="primary" disabled={busy} onClick={() => void mutate(confirm, "publish")}>
            {confirm.published ? "確認下架" : "確認發布"}
          </button>
        </div>
      </section>
    </div>}
  </main>;
}
