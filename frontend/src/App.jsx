import { useEffect, useState } from "react";
import AuthBanner from "./components/AuthBanner.jsx";
import SessionsTable from "./components/SessionsTable/SessionsTable.jsx";
import ReviewPanel from "./components/ReviewPanel/ReviewPanel.jsx";
import EvalSetsPage from "./components/EvalSets/EvalSetsPage.jsx";
import EvalSetDetailPage from "./components/EvalSets/EvalSetDetailPage.jsx";
import EvalPlaybookPage from "./components/EvalPlaybook/EvalPlaybookPage.jsx";
import AgentsPage from "./components/Agents/AgentsPage.jsx";
import { api, loadBasicAuth, setBasicAuth } from "./api/client.js";
import { loadRuntimeConfig } from "./config.js";

function LoginForm({ onReady }) {
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState(null);
  const submit = async (e) => {
    e.preventDefault();
    setBasicAuth(u, p);
    try {
      await api.listSessions({ page: 1, page_size: 1 });
      onReady();
    } catch (ex) {
      setErr(ex.message);
    }
  };
  return (
    <main style={{ maxWidth: 360, margin: "60px auto" }}>
      <h2>EvalKit sign in</h2>
      <form onSubmit={submit}>
        <label>Username</label>
        <input value={u} onChange={(e) => setU(e.target.value)} autoFocus />
        <label>Password</label>
        <input type="password" value={p} onChange={(e) => setP(e.target.value)} />
        <div style={{ marginTop: 12 }}>
          <button className="btn primary">Sign in</button>
        </div>
        {err && <p className="status err">{err}</p>}
      </form>
    </main>
  );
}

export default function App() {
  const [ready, setReady] = useState(false);
  const [view, setView] = useState("sessions");
  const [openEvalSet, setOpenEvalSet] = useState(null); // string | null
  const [openSessionId, setOpenSessionId] = useState(null);
  const [cfg, setCfg] = useState(null);
  const [needsAuth, setNeedsAuth] = useState(false);

  useEffect(() => {
    (async () => {
      const runtime = await loadRuntimeConfig();
      setCfg(runtime);
      loadBasicAuth();
      if (!runtime.auth_enabled) {
        setReady(true);
        return;
      }
      try {
        await api.listSessions({ page: 1, page_size: 1 });
        setReady(true);
      } catch (ex) {
        if (ex.status === 401) setNeedsAuth(true);
        else setReady(true);
      }
    })();
  }, []);

  if (!cfg) return <main style={{ padding: 24 }}>Loading…</main>;
  if (needsAuth && !ready)
    return <LoginForm onReady={() => { setReady(true); setNeedsAuth(false); }} />;

  return (
    <>
      <header className="app-header">
        <h1>EvalKit — {cfg.platform_name}</h1>
        <nav>
          <button className={view === "sessions" ? "active" : ""} onClick={() => setView("sessions")}>
            Sessions
          </button>
          <button
            className={view === "eval-sets" ? "active" : ""}
            onClick={() => {
              setView("eval-sets");
              setOpenEvalSet(null);
            }}
          >
            Eval Sets
          </button>
          <button
            className={view === "playbook" ? "active" : ""}
            onClick={() => setView("playbook")}
          >
            Playbook
          </button>
          <button
            className={view === "agents" ? "active" : ""}
            onClick={() => setView("agents")}
          >
            Agents
          </button>
        </nav>
      </header>
      <AuthBanner />
      <main>
        {view === "sessions" && (
          <SessionsTable onOpenSession={(id) => setOpenSessionId(id)} />
        )}
        {view === "eval-sets" && !openEvalSet && (
          <EvalSetsPage onOpen={(name) => setOpenEvalSet(name)} />
        )}
        {view === "eval-sets" && openEvalSet && (
          <EvalSetDetailPage name={openEvalSet} onBack={() => setOpenEvalSet(null)} />
        )}
        {view === "playbook" && <EvalPlaybookPage />}
        {view === "agents" && <AgentsPage />}
      </main>
      {openSessionId && (
        <ReviewPanel
          sessionId={openSessionId}
          onClose={() => setOpenSessionId(null)}
        />
      )}
    </>
  );
}
