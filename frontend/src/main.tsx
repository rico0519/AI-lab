import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { AudioLines, BookOpen, Circle, Settings2 } from "lucide-react";
import { request, type Health } from "./api";
import { Student } from "./student";
import { Admin } from "./admin";
import "./styles.css";

function App() {
  const admin = window.location.pathname === "/admin";
  const [health, setHealth] = useState<Health>();
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    request<Health>("/health", { signal: controller.signal })
      .then(setHealth)
      .catch((error) => {
        if (error.name !== "AbortError") setOffline(true);
      });
    return () => controller.abort();
  }, []);

  return (
    <>
      <header className="topbar">
        <div className="top-wrap">
          <a className="brand" href="/" aria-label="回聲課堂首頁">
            <span className="brand-icon"><AudioLines size={23} /></span>
            <span>回聲課堂<small>ListenLab</small></span>
          </a>
          <nav aria-label="主要功能">
            <a href="/" aria-current={!admin ? "page" : undefined}><BookOpen size={16} /> 課堂搜尋</a>
            <a href="/admin" aria-current={admin ? "page" : undefined}><Settings2 size={16} /> 錄音管理</a>
          </nav>
          <span className={offline ? "local down" : "local"} role="status">
            <Circle size={7} fill="currentColor" /> {offline ? "無法連線" : "本機工作區"}
          </span>
        </div>
      </header>
      {admin ? <Admin health={health} /> : <Student health={health} />}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
