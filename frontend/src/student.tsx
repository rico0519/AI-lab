import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowDown, ArrowRight, AudioLines, BookOpen, ChevronDown, Clock3, FileText,
  Headphones, Play, Search, SlidersHorizontal,
} from "lucide-react";
import {
  message, request, stamp, type Clip, type Course, type Health, type Hit,
  type Lecture, type QueryMode, type SearchResponse,
} from "./api";

const METHODS: Record<QueryMode, string> = { hybrid: "混合檢索", keyword: "關鍵字", semantic: "語意搜尋" };
const EXAMPLES = ["Dropout 在預測時也要開嗎？", "小球下坡保留速度的比喻是什麼？", "老師怎麼解釋模型只記得考古題？"];

type Selection = { lectureId: string; title: string; clip?: Clip; version: number };

function Player({ selection }: { selection: Selection }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [open, setOpen] = useState(false);
  const [issue, setIssue] = useState("");
  const start = selection.clip?.start_ms ?? 0;
  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    setIssue("");
    function seek() {
      if (!element) return;
      element.currentTime = start / 1000;
      void element.play().catch(() => {});
    }
    if (element.readyState >= 1) seek();
    else element.addEventListener("loadedmetadata", seek, { once: true });
    return () => element.removeEventListener("loadedmetadata", seek);
  }, [selection.lectureId, selection.version, start]);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    request<Clip[]>("/lectures/" + selection.lectureId + "/segments", { signal: controller.signal })
      .then(setClips)
      .catch((error) => {
        if (error.name !== "AbortError") setIssue(message(error));
      });
    return () => controller.abort();
  }, [open, selection.lectureId]);

  return (
    <aside className="panel player" aria-label="原音播放器">
      <header className="section-icon"><Headphones size={18} /> 原音播放器</header>
      <p className="player-title">{selection.title}</p>
      {selection.clip && <>
        <span className="timestamp"><Clock3 size={13} /> {stamp(start)}–{stamp(selection.clip.end_ms)}</span>
        <blockquote>{selection.clip.text}</blockquote>
      </>}
      <audio ref={audio} controls preload="metadata" aria-label="課堂原音"
        src={"/api/lectures/" + selection.lectureId + "/audio"}
        onError={() => setIssue("原音暫時無法播放。錄音可能已下架。")} />
      {issue && <p className="error" role="alert">{issue}</p>}
      <button type="button" className="text-button transcript-toggle" onClick={() => setOpen(!open)}
        aria-expanded={open}><FileText size={15} /> {open ? "收起完整逐字稿" : "查看完整逐字稿"} <ChevronDown size={14} /></button>
      {open && <ol className="transcript">
        {clips.map((clip) => <li key={clip.id}>
          <button className="timestamp" onClick={() => {
            if (audio.current) audio.current.currentTime = clip.start_ms / 1000;
          }}>{stamp(clip.start_ms)}</button>
          <span>{clip.text}</span>
        </li>)}
      </ol>}
    </aside>
  );
}

function HitCard({ hit, active, play }: { hit: Hit; active: boolean; play: () => void }) {
  return <article className={"hit " + (active ? "active" : "")}>
    <div className="hit-title"><BookOpen size={15} /> <strong>{hit.lecture_title}</strong></div>
    <p>{hit.text}</p>
    <button className="clip-button" onClick={play}>
      <Play size={13} fill="currentColor" /> 播放 {stamp(hit.start_ms)}–{stamp(hit.end_ms)}
    </button>
  </article>;
}

export function Student({ health }: { health?: Health }) {
  const [courses, setCourses] = useState<Course[]>([]);
  const [course, setCourse] = useState("neural-networks");
  const [lectures, setLectures] = useState<Lecture[]>([]);
  const [phrase, setPhrase] = useState("");
  const [mode, setMode] = useState<QueryMode>("keyword");
  const [useAnswer, setUseAnswer] = useState(false);
  const [found, setFound] = useState<SearchResponse>();
  const [selected, setSelected] = useState<Selection>();
  const [busy, setBusy] = useState(false);
  const [issue, setIssue] = useState("");
  const active = useRef<AbortController>(null);

  useEffect(() => {
    const controller = new AbortController();
    request<Course[]>("/courses", { signal: controller.signal }).then(setCourses).catch((error) => {
      if (error.name !== "AbortError") setIssue(message(error));
    });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    request<Lecture[]>("/lectures?course_id=" + encodeURIComponent(course), { signal: controller.signal })
      .then(setLectures)
      .catch((error) => {
        if (error.name !== "AbortError") setIssue(message(error));
      });
    return () => {
      controller.abort();
      active.current?.abort();
    };
  }, [course]);

  async function search(query: string) {
    if (!query.trim()) return;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setIssue("");
    setFound(undefined);
    try {
      const results = await request<SearchResponse>("/search", {
        method: "POST",
        signal: controller.signal,
        body: JSON.stringify({ query, mode, course_id: course, answer: useAnswer, limit: 5 }),
      });
      setFound(results);
    } catch (error) {
      if (!controller.signal.aborted) setIssue(message(error));
    } finally {
      if (active.current === controller) setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void search(phrase.trim());
  }

  function play(hit: Hit) {
    setSelected((current) => ({
      lectureId: hit.lecture_id,
      title: hit.lecture_title,
      clip: hit,
      version: (current?.version ?? 0) + 1,
    }));
  }

  const exampleCourse = course === "neural-networks" && lectures.some((lecture) => lecture.id.startsWith("demo-"));

  return (
    <main className="container student">
      <section className="hero" aria-labelledby="app-title">
        <div className="wave-art" aria-hidden="true">
          {Array.from({ length: 55 }, (_, n) => <span key={n} style={{
            height: (10 + 138 * (0.3 + 0.7 * Math.abs(Math.sin(n * 0.99))) * Math.sin(Math.PI * (n + 1) / 57)) + "px",
          }} />)}
        </div>
        <div className="hero-content">
          <div className="hero-context"><AudioLines size={17} /> 課堂錄音搜尋</div>
          <h1 id="app-title">找到老師講解的那一刻</h1>
          <p>用一句話搜尋課堂逐字稿，點選結果直接回聽原音。</p>
          <form className="searchbar" onSubmit={submit} aria-label="搜尋課堂錄音">
            <Search size={22} aria-hidden="true" />
            <input aria-label="搜尋問題" placeholder="輸入概念、術語或你記得的例子"
              value={phrase} onChange={(event) => setPhrase(event.target.value)} maxLength={250} required />
            <button type="submit" className="primary" disabled={busy || !phrase.trim()}>
              {busy ? "搜尋中…" : "搜尋"} <ArrowRight size={17} />
            </button>
          </form>
          {exampleCourse && <div className="examples" aria-label="試用問題">
            {EXAMPLES.map((item) => <button key={item} type="button" onClick={() => {
              setPhrase(item);
              void search(item);
            }}>{item} <ArrowRight size={12} /></button>)}
          </div>}
        </div>
      </section>
      <div className="toolbar">
        <label className="control"><BookOpen size={16} /> <span>課程</span>
          <select aria-label="課程" value={course} onChange={(event) => {
            setCourse(event.target.value);
            setLectures([]);
            setFound(undefined);
            setSelected(undefined);
            setIssue("");
          }}>
            {courses.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
        </label>
        <label className="control"><SlidersHorizontal size={16} /> <span>模式</span>
          <select aria-label="搜尋模式" value={mode} onChange={(event) => setMode(event.target.value as QueryMode)}>
            {Object.entries(METHODS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        {health?.ollama_configured && <label className="control">
          <input type="checkbox" checked={useAnswer} onChange={(event) => setUseAnswer(event.target.checked)} />
          產生有引用的回答
        </label>}
      </div>
      {issue && <p className="error" role="alert">{issue}</p>}
      <div className="columns">
        <section className="results">
          <header className="section-header">
            <h2>{found || busy ? "搜尋結果" : "課程錄音"}</h2>
            <span>{found ? METHODS[found.mode] + " · " + found.results.length + " 段" : lectures.length + " 份錄音"}</span>
          </header>
          {busy && <div className="empty" role="status">正在查找相關片段…</div>}
          {found && <>
            {found.answer && <div className="panel generated">
              <h3>有引用的回答</h3><p>{found.answer.text}</p>
              <div className="answer-citations">
                {found.answer.segment_ids.map((id) => {
                  const hit = found.results.find((item) => item.id === id);
                  return hit && <button key={id} className="timestamp" onClick={() => play(hit)}>
                    <Play size={12} /> {hit.lecture_title} · {stamp(hit.start_ms)}
                  </button>;
                })}
              </div>
            </div>}
            {found.answer_unavailable && <p className="muted">這次沒有產生回答，可查看下列原始片段。</p>}
            {found.results.length === 0 && <div className="empty">
              <Search size={27} /><strong>沒有找到足夠相關的片段</strong>
              <p>試試課堂術語、英文縮寫，或確認選擇的課程。</p>
            </div>}
            <div className="card-list">
              {found.results.map((hit) => <HitCard key={hit.id} hit={hit}
                active={selected?.clip?.id === hit.id} play={() => play(hit)} />)}
            </div>
          </>}
          {!found && !busy && (lectures.length ? <div className="card-list">
            {lectures.map((lecture) => <button key={lecture.id} className="recording" onClick={() =>
              setSelected((current) => ({ lectureId: lecture.id, title: lecture.title, version: (current?.version ?? 0) + 1 }))
            }>
              <span className="recording-icon"><AudioLines size={22} /></span>
              <span><strong>{lecture.title}</strong><small>{stamp(lecture.duration_ms)}{lecture.id.startsWith("demo-") ? " · 合成示範" : ""}</small></span>
              <Play className="recording-play" size={18} />
            </button>)}
          </div> : <div className="empty"><BookOpen size={26} /><strong>這門課還沒有發布錄音</strong>
            <a href="/admin" className="text-button">前往錄音管理 <ArrowRight size={15} /></a>
          </div>)}
        </section>
        {selected ? <Player key={selected.lectureId} selection={selected} /> : <aside className="panel player placeholder">
          <header className="section-icon"><Headphones size={18} /> 原音播放器</header>
          <span className="headphone-art"><Headphones size={34} strokeWidth={1.4} /></span>
          <p>選一段結果就能回聽</p>
          <small><ArrowDown size={13} /> 也可從課程錄音列表開始</small>
        </aside>}
      </div>
    </main>
  );
}
