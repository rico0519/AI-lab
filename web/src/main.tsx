import { StrictMode, useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { api, errorMessage, isAgent, roleNames, type Info, type Role, type Session } from "./api";
import { Support } from "./support";
import { Admin } from "./admin";
import "./styles.css";

const isAdminPage = window.location.pathname.replace(/\/$/, "") === "/admin";
const roles: Role[] = isAdminPage ? ["supervisor", "it"] : ["agent_a", "agent_b"];

const descriptions: Record<Role, string> = {
  agent_a: "使用案件承辦身分查詢 C-017 的交接紀錄。",
  agent_b: "用另一位客服身分驗證案件的讀取範圍。",
  supervisor: "維護交接紀錄，核對草稿後發布。",
  it: "管理客服帳號可讀取的客戶範圍。",
};
const signInLabels: Record<Role, string> = {
  agent_a: "以客服 A 進入",
  agent_b: "以客服 B 進入",
  supervisor: "以客服主管進入",
  it: "以 IT 管理員進入",
};

function SignIn({
  info, busy, onLogin,
}: { info: Info; busy: boolean; onLogin: (role: Role, password?: string) => Promise<void> }) {
  const [selected, setSelected] = useState<Role>(roles[0]);
  const [password, setPassword] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void onLogin(selected, password);
  }

  return (
    <section className="sign-in" aria-labelledby="sign-in-heading">
      <h2 id="sign-in-heading">{info.demo ? "選擇示範身分" : "登入工作區"}</h2>
      {info.demo ? (
        <div className="role-options">
          {roles.map((role, index) => (
            <div key={role}>
              <h3>{roleNames[role]}</h3>
              <p>{descriptions[role]}</p>
              <button className={index === 0 ? "primary" : "outline"} type="button"
                disabled={busy} onClick={() => void onLogin(role)}>
                {signInLabels[role]}
              </button>
            </div>
          ))}
        </div>
      ) : (
        <form className="login-form" onSubmit={submit}>
          <label htmlFor="role">身分</label>
          <select id="role" value={selected} onChange={(event) => setSelected(event.target.value as Role)}>
            {roles.map((role) => <option key={role} value={role}>{roleNames[role]}</option>)}
          </select>
          <label htmlFor="password">密碼</label>
          <input id="password" type="password" autoComplete="current-password" maxLength={250}
            value={password} onChange={(event) => setPassword(event.target.value)} required />
          <button className="primary" type="submit" disabled={busy}>登入</button>
        </form>
      )}
    </section>
  );
}

function App() {
  const [info, setInfo] = useState<Info>();
  const [session, setSession] = useState<Session>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api<Info>("/info"), api<Session>("/session")]).then(([site, current]) => {
      setInfo(site);
      setSession(current);
    }).catch((failure) => setError(errorMessage(failure)));
  }, []);

  useEffect(() => {
    if (busy) return;
    let active = true;
    const refresh = () => api<Session>("/session").then((current) => {
      if (active) setSession(current);
    }).catch(() => undefined);
    window.addEventListener("focus", refresh);
    return () => {
      active = false;
      window.removeEventListener("focus", refresh);
    };
  }, [busy]);

  async function login(role: Role, password = "") {
    setBusy(true);
    setError("");
    try {
      setSession(await api<Session>("/session", "POST", { role, password }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    setBusy(true);
    setError("");
    try {
      await api("/session", "DELETE");
      setSession((previous) => previous && { ...previous, role: null, customer_ids: [] });
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const activeRole = session?.role && roles.includes(session.role) ? session.role : null;
  const experience = isAdminPage ? "管理後台" : "客服前台";

  return (
    <div className="site">
      <header className="top">
        <div className="shell top-inner">
          <a href="/" className="brand" aria-label="Intra 企業知識助理首頁">
            <span className="wordmark">Intra</span><span>企業知識助理</span>
          </a>
          <nav aria-label="網站入口">
            <a href="/" aria-current={isAdminPage ? undefined : "page"}>客服前台</a>
            <a href="/admin" aria-current={isAdminPage ? "page" : undefined}>管理後台</a>
          </nav>
        </div>
      </header>
      <main className="shell site-body">
        <header className="page-heading admin-heading">
          <div>
            <p className="eyebrow">{experience}</p>
            <h1>{isAdminPage ? "交接紀錄工作台" : "查案件進度"}</h1>
            <p className="lede">
              {isAdminPage
                ? "管理案件查閱範圍，核對新紀錄後再發布。"
                : "查詢交接進度與下一步，並回到工單核對來源。"}
            </p>
          </div>
          {activeRole && (
            <div className="role-tools">
              <span className="current-role">{roleNames[activeRole]}</span>
              <button className="text-button" type="button" disabled={busy} onClick={() => void logout()}>
                切換身分
              </button>
            </div>
          )}
        </header>
        {error && <p className="message error" role="alert">{error}</p>}
        {!error && (!info || !session) && <p className="muted" role="status">正在讀取工作區…</p>}
        {info && session && (
          !activeRole ? <SignIn info={info} busy={busy} onLogin={login} /> :
            isAgent(activeRole)
              ? <Support key={activeRole + ":" + session.customer_ids.join(",")} info={info}
                  customerIds={session.customer_ids} />
              : <Admin key={activeRole} role={activeRole} />
        )}
      </main>
      <footer className="shell footer">
        <span>{info?.name ?? "Intra 企業知識助理"}</span>
        {info?.demo && <span>自編案件資料</span>}
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
