function StatusBadge({ status }) {
  if (!status) return null;
  const palette = {
    success: { bg: "#e7f6ec", fg: "#1e4620" },
    failed: { bg: "#fdecea", fg: "#611a15" },
    in_progress: { bg: "#fff4e5", fg: "#6b4a00" },
  };
  const c = palette[status] || { bg: "#eef0f4", fg: "#1f2933" };
  return (
    <span
      style={{
        background: c.bg,
        color: c.fg,
        padding: "1px 6px",
        borderRadius: 10,
        fontSize: 11,
      }}
    >
      {status}
    </span>
  );
}

function preview(value, max = 200) {
  if (value == null) return "";
  const s = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return s.length > max ? `${s.slice(0, max)}…` : s;
}

export default function ToolTraceTimeline({ trace }) {
  if (!trace || trace.length === 0) {
    return (
      <div className="hint" style={{ padding: 12 }}>
        No tool calls recorded for this turn.
      </div>
    );
  }
  return (
    <ol style={{ paddingLeft: 18, margin: "8px 0" }}>
      {trace.map((t, i) => (
        <li key={i} style={{ marginBottom: 10 }}>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <strong>{t.name || "(unnamed)"}</strong>
            <StatusBadge status={t.status} />
            {t.started_at && <span className="hint">{t.started_at}</span>}
          </div>
          {t.input != null && (
            <details style={{ marginTop: 4 }}>
              <summary className="hint">input ({preview(t.input, 60)})</summary>
              <pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>{preview(t.input, 4000)}</pre>
            </details>
          )}
          {t.output != null && t.output !== t.input && (
            <details style={{ marginTop: 4 }}>
              <summary className="hint">output ({preview(t.output, 60)})</summary>
              <pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>{preview(t.output, 4000)}</pre>
            </details>
          )}
        </li>
      ))}
    </ol>
  );
}
