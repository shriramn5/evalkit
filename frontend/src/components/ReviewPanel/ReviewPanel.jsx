import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import { getRuntimeConfig } from "../../config.js";
import SessionConversation from "./SessionConversation.jsx";
import EvalSidebar from "./EvalSidebar.jsx";

export default function ReviewPanel({ sessionId, onClose }) {
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(null);
  const [messages, setMessages] = useState([]);
  const [selected, setSelected] = useState(new Set());
  const [suggestions, setSuggestions] = useState({}); // messageId -> suggestion
  const [summary, setSummary] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeErr, setAnalyzeErr] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const resp = await api.getSession(sessionId);
        if (!cancelled) setMessages(resp.messages || []);
      } catch (ex) {
        if (!cancelled) setErr(ex.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  const toggle = (id) => {
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  const runAnalyze = async () => {
    const runtimeCfg = getRuntimeConfig();
    if (!runtimeCfg?.llm_enabled) return;
    if (selected.size === 0) {
      setAnalyzeErr("Select at least one message before running Auto-Analyze.");
      return;
    }
    setAnalyzing(true);
    setAnalyzeErr(null);
    try {
      const resp = await api.analyze({
        session_id: sessionId,
        selected_message_ids: [...selected],
      });
      setSummary(resp.session_summary || "");
      const map = {};
      (resp.suggestions || []).forEach((s) => (map[s.message_id] = s.suggested_ideal_response));
      setSuggestions(map);
    } catch (ex) {
      setAnalyzeErr(ex.message);
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="review-panel">
      <button className="close" onClick={onClose}>
        ✕ Close
      </button>
      <div className="transcript">
        <h2>Session {sessionId}</h2>
        {loading && <p>Loading session…</p>}
        {err && <div className="banner err">{err}</div>}
        {!loading && !err && (
          <SessionConversation
            messages={messages}
            selected={selected}
            onToggle={toggle}
          />
        )}
      </div>
      <div className="sidebar">
        <EvalSidebar
          sessionId={sessionId}
          messages={messages}
          selected={selected}
          suggestions={suggestions}
          sessionSummary={summary}
          analyzing={analyzing}
          analyzeErr={analyzeErr}
          onAnalyze={runAnalyze}
        />
      </div>
    </div>
  );
}
