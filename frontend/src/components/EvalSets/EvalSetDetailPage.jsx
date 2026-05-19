/**
 * EvalSetDetailPage — paginated, filterable list of entries in one eval set, with full CRUD.
 *
 * Props:
 *   name: string                 // eval set name
 *   onBack: () => void           // back to EvalSetsPage
 */

import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import ManualEntryModal from "./ManualEntryModal.jsx";

const CASE_TYPE_OPTIONS = ["", "typical", "edge", "adversarial", "nsfw"];
const LABEL_OPTIONS = ["", "good", "bad", "needs_improvement", "edge_case"];
const AGENT_TYPE_OPTIONS = [
  "",
  "text",
  "rag",
  "multimodal_image",
  "multimodal_3d",
  "multimodal_audio",
  "tool_using",
];

function caseTypeChip(value) {
  if (!value) return "—";
  const colors = {
    typical:     { bg: "#e8f0fe", fg: "#1967d2" },
    edge:        { bg: "#fef7e0", fg: "#b06000" },
    adversarial: { bg: "#fce8e6", fg: "#c5221f" },
    nsfw:        { bg: "#3c4043", fg: "#ffffff" },
  };
  const c = colors[value] || { bg: "#eee", fg: "#333" };
  return (
    <span
      style={{
        padding: "1px 8px",
        background: c.bg,
        color: c.fg,
        borderRadius: 10,
        fontSize: 11,
        fontWeight: 600,
      }}
    >
      {value}
    </span>
  );
}

export default function EvalSetDetailPage({ name, onBack }) {
  const [entries, setEntries] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, page_size: 25, total_count: 0, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(null);
  const [filterCase, setFilterCase] = useState("");
  const [filterLabel, setFilterLabel] = useState("");
  const [filterAgentType, setFilterAgentType] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [showManual, setShowManual] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const resp = await api.listEvalSetEntries(name, {
          page: pagination.page,
          page_size: pagination.page_size,
          case_type: filterCase || undefined,
          label: filterLabel || undefined,
          agent_type: filterAgentType || undefined,
        });
        if (cancelled) return;
        setEntries(resp.entries || []);
        setPagination((p) => ({ ...p, ...(resp.pagination || {}) }));
      } catch (ex) {
        if (!cancelled) setErr(ex.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [name, pagination.page, pagination.page_size, filterCase, filterLabel, filterAgentType, reloadKey]);

  // Roll-up over the visible page (cheap and good enough for at-a-glance).
  const rollup = (() => {
    const out = { byType: {}, byCase: {}, byLabel: {}, pillarAvg: {} };
    const sums = { effectiveness: 0, efficiency: 0, robustness: 0, safety: 0 };
    const counts = { effectiveness: 0, efficiency: 0, robustness: 0, safety: 0 };
    for (const e of entries) {
      const t = e.agent_type || "—";
      const c = e.case_type || "—";
      const l = e.reviewer?.label || "—";
      out.byType[t] = (out.byType[t] || 0) + 1;
      out.byCase[c] = (out.byCase[c] || 0) + 1;
      out.byLabel[l] = (out.byLabel[l] || 0) + 1;
      const ps = e.pillar_scores || {};
      for (const k of Object.keys(sums)) {
        if (typeof ps[k] === "number") {
          sums[k] += ps[k];
          counts[k] += 1;
        }
      }
    }
    for (const k of Object.keys(sums)) {
      out.pillarAvg[k] = counts[k] ? (sums[k] / counts[k]).toFixed(1) : null;
    }
    return out;
  })();

  const remove = async (id) => {
    if (!window.confirm("Soft-delete this entry?")) return;
    try {
      await api.deleteEvalSetEntry(name, id);
      setEntries((es) => es.filter((e) => e.id !== id));
      if (selectedId === id) setSelectedId(null);
    } catch (ex) {
      window.alert(`Delete failed: ${ex.message}`);
    }
  };

  const selected = entries.find((e) => e.id === selectedId);

  return (
    <section style={{ padding: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 12 }}>
        <button className="btn secondary" onClick={onBack} style={{ fontSize: 12 }}>
          ← Back to eval sets
        </button>
        <h2 style={{ margin: 0 }}>«{name}»</h2>
        <span className="hint">{pagination.total_count} entries</span>
        <div style={{ flex: 1 }} />
        <button className="btn primary" onClick={() => setShowManual(true)}>
          + Add manual entry
        </button>
      </div>

      <div style={{ display: "flex", gap: 8, marginBottom: 8, fontSize: 13 }}>
        <label>
          Case type:{" "}
          <select value={filterCase} onChange={(e) => setFilterCase(e.target.value)}>
            {CASE_TYPE_OPTIONS.map((o) => (
              <option key={o || "all"} value={o}>
                {o || "all"}
              </option>
            ))}
          </select>
        </label>
        <label>
          Label:{" "}
          <select value={filterLabel} onChange={(e) => setFilterLabel(e.target.value)}>
            {LABEL_OPTIONS.map((o) => (
              <option key={o || "all"} value={o}>
                {o || "all"}
              </option>
            ))}
          </select>
        </label>
        <label>
          Agent type:{" "}
          <select value={filterAgentType} onChange={(e) => setFilterAgentType(e.target.value)}>
            {AGENT_TYPE_OPTIONS.map((o) => (
              <option key={o || "all"} value={o}>
                {o || "all"}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* 005 Phase J: roll-up summary over the visible page */}
      {!loading && entries.length > 0 && (
        <div
          style={{
            display: "flex",
            gap: 16,
            flexWrap: "wrap",
            padding: 8,
            border: "1px dashed #ccc",
            borderRadius: 4,
            marginBottom: 8,
            fontSize: 12,
            background: "#fafbff",
          }}
        >
          <RollupBlock title="By agent type" data={rollup.byType} />
          <RollupBlock title="By case type" data={rollup.byCase} />
          <RollupBlock title="By label" data={rollup.byLabel} />
          <PillarRollup title="Pillar averages" data={rollup.pillarAvg} />
        </div>
      )}

      {err && <div className="banner err">{err}</div>}
      {loading && <p>Loading…</p>}

      <div style={{ display: "flex", gap: 12 }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          {!loading && entries.length === 0 && (
            <p className="hint">No entries match these filters.</p>
          )}
          {!loading && entries.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Type</th>
                  <th>Agent</th>
                  <th>Label</th>
                  <th>Score</th>
                  <th>Reviewer</th>
                  <th>Created</th>
                  <th>User input</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {entries.map((e) => (
                  <tr
                    key={e.id}
                    onClick={() => setSelectedId(e.id)}
                    style={{
                      cursor: "pointer",
                      background: selectedId === e.id ? "#f0f7ff" : undefined,
                    }}
                  >
                    <td>{caseTypeChip(e.case_type)}</td>
                    <td className="hint" style={{ fontSize: 11 }}>{e.agent_type || "—"}</td>
                    <td>{e.agent_name || "—"}</td>
                    <td>{e.reviewer?.label || "—"}</td>
                    <td>{e.llm_suggestion?.overall_score ?? e.llm_suggestion?.score ?? "—"}</td>
                    <td>{e.reviewer_id}</td>
                    <td className="hint" style={{ fontSize: 11 }}>
                      {e.created_at?.slice(0, 19)}
                    </td>
                    <td className="hint" style={{ maxWidth: 260, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {e.captured?.user_input}
                    </td>
                    <td onClick={(ev) => ev.stopPropagation()}>
                      <button
                        className="btn secondary"
                        style={{ fontSize: 11, padding: "1px 6px" }}
                        onClick={() => remove(e.id)}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {pagination.total_pages > 1 && (
            <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
              <button
                className="btn secondary"
                disabled={pagination.page <= 1}
                onClick={() => setPagination((p) => ({ ...p, page: p.page - 1 }))}
              >
                ‹ Prev
              </button>
              <span className="hint">
                Page {pagination.page} of {pagination.total_pages}
              </span>
              <button
                className="btn secondary"
                disabled={pagination.page >= pagination.total_pages}
                onClick={() => setPagination((p) => ({ ...p, page: p.page + 1 }))}
              >
                Next ›
              </button>
            </div>
          )}
        </div>

        {selected && (
          <aside
            style={{
              width: 380,
              border: "1px solid #ddd",
              padding: 12,
              borderRadius: 4,
              fontSize: 13,
              maxHeight: "70vh",
              overflowY: "auto",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <strong>Entry detail</strong>
              <button
                onClick={() => setSelectedId(null)}
                style={{ background: "none", border: "none", fontSize: 18, cursor: "pointer" }}
              >
                ×
              </button>
            </div>
            <div className="hint" style={{ fontSize: 11, marginBottom: 8 }}>
              {selected.id}
            </div>
            <div>
              <strong>Case:</strong> {caseTypeChip(selected.case_type)}
            </div>
            <div>
              <strong>Agent:</strong> {selected.agent_name || "—"}
            </div>
            <div>
              <strong>Label:</strong> {selected.reviewer?.label || "—"}
            </div>
            <div style={{ marginTop: 8 }}>
              <strong>User input:</strong>
              <div className="hint" style={{ whiteSpace: "pre-wrap" }}>
                {selected.captured?.user_input}
              </div>
            </div>
            <div style={{ marginTop: 8 }}>
              <strong>Expected response:</strong>
              <div className="hint" style={{ whiteSpace: "pre-wrap" }}>
                {selected.reviewer?.expected_response}
              </div>
            </div>
            {(selected.reviewer?.expected_trajectory?.length || 0) > 0 && (
              <div style={{ marginTop: 8 }}>
                <strong>Expected trajectory:</strong>
                <ol style={{ paddingLeft: 18, fontSize: 12 }}>
                  {selected.reviewer.expected_trajectory.map((s, i) => (
                    <li key={i}>
                      <code>{s.name}</code> — <em>{s.status}</em>
                    </li>
                  ))}
                </ol>
              </div>
            )}
            {selected.reviewer?.remarks && (
              <div style={{ marginTop: 8 }}>
                <strong>Remarks:</strong>
                <div className="hint" style={{ whiteSpace: "pre-wrap" }}>
                  {selected.reviewer.remarks}
                </div>
              </div>
            )}
          </aside>
        )}
      </div>

      {showManual && (
        <ManualEntryModal
          evalSetName={name}
          onClose={() => setShowManual(false)}
          onCreated={() => {
            setShowManual(false);
            setReloadKey((k) => k + 1);
          }}
        />
      )}
    </section>
  );
}

function RollupBlock({ title, data }) {
  const items = Object.entries(data).sort((a, b) => b[1] - a[1]);
  return (
    <div>
      <div style={{ fontWeight: 600 }}>{title}</div>
      <div>
        {items.map(([k, v]) => (
          <span
            key={k}
            style={{
              display: "inline-block",
              marginRight: 6,
              padding: "1px 6px",
              background: "#eef",
              borderRadius: 8,
            }}
          >
            {k}: {v}
          </span>
        ))}
      </div>
    </div>
  );
}

function PillarRollup({ title, data }) {
  return (
    <div>
      <div style={{ fontWeight: 600 }}>{title}</div>
      <div>
        {["effectiveness", "efficiency", "robustness", "safety"].map((k) => (
          <span
            key={k}
            style={{
              display: "inline-block",
              marginRight: 6,
              padding: "1px 6px",
              background: "#eef",
              borderRadius: 8,
            }}
          >
            {k}: {data[k] ?? "—"}
          </span>
        ))}
      </div>
    </div>
  );
}
