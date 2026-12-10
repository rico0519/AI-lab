import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, errorMessage, type Info } from "./api";
import { Student } from "./student";
import { Admin } from "./admin";
import "./styles.css";

const admin = window.location.pathname === "/admin";

function App() {
  const [info, setInfo] = useState<Info>();
  const [error, setError] = useState("");

  useEffect(() => {
    api<Info>("/info").then(setInfo).catch((failure) => setError(errorMessage(failure)));
  }, []);

  return (
    <div className="site">
      <header className="top">
        <div className="shell top-inner">
          <a href="/" className="brand" aria-label="Intra AI知識助理首頁">
            <span className="wordmark">Intra</span>
            <span>AI 知識助理</span>
          </a>
          <nav aria-label="網站入口">
            <a href="/" aria-current={admin ? undefined : "page"}>學生前台</a>
            <a href="/admin" aria-current={admin ? "page" : undefined}>教學後台</a>
          </nav>
        </div>
      </header>
      <div className="shell site-body">
        {error && <p className="message error" role="alert">{error}</p>}
        {!error && !info && <p className="muted" role="status">正在讀取課程設定…</p>}
        {info && (admin ? <Admin info={info} /> : <Student info={info} />)}
      </div>
      <footer className="shell footer">
        <span>Intra AI知識助理</span>
        {info?.demo && <span>課程 DEMO · 自編示範資料</span>}
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
