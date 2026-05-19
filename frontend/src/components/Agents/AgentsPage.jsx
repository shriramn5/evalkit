/**
 * 005 Phase J — per-agent overview page.
 *
 * Pick an agent name. Show:
 *   - resolved agent type (from latest eval entries)
 *   - playbook entry count + top 3 rationales
 *   - prompt suggestions awaiting reviewer action
 *
 * No new endpoints — composes existing playbook + prompt-suggestion APIs.
 */

import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import AgentChips from "./AgentChips.jsx";

const STATUS_COLORS = {
  proposed: { bg: "#fef7e0", fg: "#b06000" },
  accepted: { bg: "#e6f4ea", fg: "#0d652d" },
  rejected: { bg: "#fce8e6", fg: "#a50e0e" },
  archived: { bg: "#eee",    fg: "#666" },
};

export default function AgentsPage() {
  const [agentName, setAgentName] = useState("");
  const [agents, setAgents] = useState([]);
  const [playbook, setPlaybook] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  // Pull all agents that have playbook or prompt activity so the chips render.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const resp = await api.listAgents();
        if (cancelled) return;
        const list = resp.agents || [];
        setAgents(list);
        if (!agentName && list.length > 0) setAgentName(list[0].agent_name);
      } catch {
        // Best-effort.
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  useEffect(() => {
    if (!agentName.trim()) {
      setPlaybook([]);
      setSuggestions([]);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const [pb, ps] = await Promise.all([
          api.listPlaybookEntries({ agent_name: agentName, limit: 200 }),
          api.listPromptSuggestions({ agent_name: agentName, limit: 200 }),
        ]);
        if (cancelled) return;
        setPlaybook(pb.entries || []);
        setSuggestions(ps.entries || []);
      } catch (ex) {
        if (!cancelled) setErr(ex.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [agentName, reloadKey]);

  const setStatus = async (id, status) => {
    try {
      await api.patchPromptSuggestion(id, { status });
      setReloadKey((k) => k + 1);
    } catch (ex) {
      window.alert(`Update failed: ${ex.message}`);
    }
  };

  const proposed = suggestions.filter((s) => s.status === "proposed");

  return (
    <section style={{ padding: 16 }}>
      <h2>Agents</h2>
      <p className="hint">
        Per-agent view: durable Eval Playbook wisdom + system-prompt suggestions
        awaiting reviewer triage. The backend never auto-applies prompt diffs to
        a live agent — accepted suggestions are exported by hand.
      </p>

      <div style={{ marginBottom: 12 }}>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <label>
            Agent name:{" "}
            <input
              type="text"
              value={agentName}
              onChange={(e) => setAgentName(e.target.value)}
              placeholder="e.g. act"
              style={{ fontFamily: "monospace", fontSize: 13 }}
            />
          </label>
        </div>
        <AgentChips
          agents={agents}
          selected={agentName}
          onSelect={setAgentName}
          show="both"
        />
      </div>

      {err && <div className="banner err">{err}</div>}
      {loading && <p>Loading…</p>}

      {!loading && agentName && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
          <div>
            <h3>Playbook ({playbook.length})</h3>
            {playbook.length === 0 ? (
              <p className="hint">No playbook entries yet.</p>
            ) : (
              <ul style={{ paddingLeft: 16 }}>
                {playbook.slice(0, 10).map((e) => (
                  <li key={e.id} style={{ marginBottom: 6 }}>
                    <span
                      style={{
                        background: "#eef",
                        padding: "1px 6px",
                        borderRadius: 8,
                        fontSize: 11,
                        marginRight: 6,
                      }}
                    >
                      {e.confidence}
                    </span>
                    <span>{e.rationale}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <h3>Prompt suggestions ({proposed.length} proposed / {suggestions.length} total)</h3>
            {suggestions.length === 0 ? (
              <p className="hint">No prompt suggestions yet.</p>
            ) : (
              <ul style={{ paddingLeft: 0, listStyle: "none" }}>
                {suggestions.map((s) => (
                  <li
                    key={s.id}
                    style={{
                      border: "1px solid #ddd",
                      borderRadius: 4,
                      padding: 8,
                      marginBottom: 6,
                      fontSize: 12,
                    }}
                  >
                    <StatusPill status={s.status} />
                    <span
                      style={{
                        marginLeft: 6,
                        background: "#eef",
                        padding: "1px 6px",
                        borderRadius: 8,
                        fontSize: 11,
                      }}
                    >
                      {s.confidence}
                    </span>
                    <span className="hint" style={{ marginLeft: 6 }}>
                      {(s.created_at || "").slice(0, 19)} by {s.created_by}
                    </span>
                    {s.rationale && (
                      <p style={{ margin: "4px 0", whiteSpace: "pre-wrap" }}>{s.rationale}</p>
                    )}
                    <pre
                      style={{
                        background: "#f6f8fa",
                        padding: 6,
                        fontSize: 11,
                        maxHeight: 200,
                        overflow: "auto",
                        whiteSpace: "pre-wrap",
                      }}
                    >
                      {s.suggested_diff}
                    </pre>
                    {s.status === "proposed" && (
                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          className="btn primary"
                          style={{ fontSize: 11, padding: "1px 8px" }}
                          onClick={() => setStatus(s.id, "accepted")}
                        >
                          Accept
                        </button>
                        <button
                          className="btn secondary"
                          style={{ fontSize: 11, padding: "1px 8px" }}
                          onClick={() => setStatus(s.id, "rejected")}
                        >
                          Reject
                        </button>
                        <button
                          className="btn secondary"
                          style={{ fontSize: 11, padding: "1px 8px" }}
                          onClick={() => setStatus(s.id, "archived")}
                        >
                          Archive
                        </button>
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function StatusPill({ status }) {
  const c = STATUS_COLORS[status] || STATUS_COLORS.proposed;
  return (
    <span
      style={{
        background: c.bg,
        color: c.fg,
        padding: "1px 6px",
        borderRadius: 8,
        fontSize: 11,
        fontWeight: 600,
      }}
    >
      {status}
    </span>
  );
}
