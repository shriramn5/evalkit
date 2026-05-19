/**
 * EvalPlaybookPage — per-agent list of playbook entries with edit / archive.
 *
 * Pick an agent name (free-text, since we don't have a registry endpoint),
 * see entries sorted by (confidence DESC, created_at DESC). Each row supports
 * inline rationale edit, confidence change, and archive.
 */

import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import AgentChips from "../Agents/AgentChips.jsx";

const CONFIDENCE_OPTIONS = ["high", "medium", "low"];
const COLOR = {
  high:   { bg: "#e6f4ea", fg: "#0d652d" },
  medium: { bg: "#fef7e0", fg: "#b06000" },
  low:    { bg: "#eee",    fg: "#666" },
};

function ConfidencePill({ value, onChange }) {
  const c = COLOR[value] || COLOR.medium;
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{
        background: c.bg,
        color: c.fg,
        border: "1px solid #ccc",
        borderRadius: 12,
        padding: "1px 8px",
        fontSize: 11,
        fontWeight: 600,
      }}
    >
      {CONFIDENCE_OPTIONS.map((o) => (
        <option key={o} value={o}>
          {o}
        </option>
      ))}
    </select>
  );
}

export default function EvalPlaybookPage() {
  const [agentName, setAgentName] = useState("");
  const [agents, setAgents] = useState([]);
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [includeArchived, setIncludeArchived] = useState(false);
  const [draftRationale, setDraftRationale] = useState({}); // id -> string
  const [reloadKey, setReloadKey] = useState(0);

  // Pull the list of agents that have any playbook/prompt entries so we can
  // render clickable chips below the input.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const resp = await api.listAgents();
        if (cancelled) return;
        const list = resp.agents || [];
        setAgents(list);
        // Auto-pick the first agent on first load if the input is empty.
        if (!agentName && list.length > 0) setAgentName(list[0].agent_name);
      } catch {
        // Best-effort; chips just won't render.
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  useEffect(() => {
    if (!agentName.trim()) {
      setEntries([]);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const resp = await api.listPlaybookEntries({
          agent_name: agentName,
          include_archived: includeArchived,
          limit: 200,
        });
        if (!cancelled) setEntries(resp.entries || []);
      } catch (ex) {
        if (!cancelled) setErr(ex.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [agentName, includeArchived, reloadKey]);

  const onPatch = async (id, patch) => {
    try {
      const updated = await api.patchPlaybookEntry(id, patch);
      setEntries((es) => es.map((e) => (e.id === id ? updated : e)));
    } catch (ex) {
      window.alert(`Update failed: ${ex.message}`);
    }
  };

  const onArchive = async (id) => {
    if (!window.confirm("Archive this playbook entry? It will be excluded from judge prompts.")) return;
    try {
      await api.archivePlaybookEntry(id);
      setReloadKey((k) => k + 1);
    } catch (ex) {
      window.alert(`Archive failed: ${ex.message}`);
    }
  };

  return (
    <section style={{ padding: 16 }}>
      <h2>Eval Playbook</h2>
      <p className="hint">
        Per-agent reviewer wisdom captured from saved eval entries. The top entries are
        injected into LLM Judge prompts for that agent (capped at ~1,500 tokens).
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
          <label style={{ fontSize: 13 }}>
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(e) => setIncludeArchived(e.target.checked)}
            />{" "}
            Show archived
          </label>
        </div>
        <AgentChips
          agents={agents}
          selected={agentName}
          onSelect={setAgentName}
          show="playbook"
        />
      </div>

      {err && <div className="banner err">{err}</div>}
      {loading && <p>Loading…</p>}

      {!loading && agentName && entries.length === 0 && (
        <p className="hint">
          No playbook entries for «{agentName}» yet. Save an eval entry with the
          <em> Add to Eval Playbook</em> checkbox to populate it.
        </p>
      )}

      {!loading && entries.length > 0 && (
        <table>
          <thead>
            <tr>
              <th style={{ width: 90 }}>Confidence</th>
              <th>Rationale</th>
              <th style={{ width: 160 }}>Model observed</th>
              <th style={{ width: 140 }}>Created</th>
              <th style={{ width: 180 }}></th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => {
              const draft = draftRationale[e.id] ?? e.rationale;
              const isDirty = draft !== e.rationale;
              return (
                <tr
                  key={e.id}
                  style={{
                    opacity: e.archived_at ? 0.5 : 1,
                    background: isDirty ? "#fffbe6" : undefined,
                  }}
                >
                  <td>
                    <ConfidencePill
                      value={e.confidence}
                      onChange={(v) => onPatch(e.id, { confidence: v })}
                    />
                  </td>
                  <td>
                    <textarea
                      value={draft}
                      rows={2}
                      onChange={(ev) =>
                        setDraftRationale({ ...draftRationale, [e.id]: ev.target.value })
                      }
                      style={{ width: "100%", fontSize: 12 }}
                    />
                  </td>
                  <td className="hint" style={{ fontSize: 11 }}>
                    {e.model_version_observed || "—"}
                  </td>
                  <td className="hint" style={{ fontSize: 11 }}>
                    {(e.created_at || "").slice(0, 19)}
                    <br />
                    by {e.created_by}
                  </td>
                  <td>
                    {isDirty && (
                      <button
                        className="btn primary"
                        style={{ fontSize: 11, padding: "1px 6px", marginRight: 4 }}
                        onClick={() => onPatch(e.id, { rationale: draft })}
                      >
                        Save
                      </button>
                    )}
                    {e.source_eval_entry_id && (
                      <span
                        className="hint"
                        title={`Source eval entry ${e.source_eval_entry_id}`}
                        style={{ fontSize: 11, marginRight: 4 }}
                      >
                        ↗ source
                      </span>
                    )}
                    {!e.archived_at && (
                      <button
                        className="btn secondary"
                        style={{ fontSize: 11, padding: "1px 6px" }}
                        onClick={() => onArchive(e.id)}
                      >
                        Archive
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
