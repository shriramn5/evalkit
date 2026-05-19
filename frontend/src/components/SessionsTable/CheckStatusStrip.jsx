function colorFor(status) {
  if (status === "pass") return "#1e7c3a";
  if (status === "fail") return "#b3261e";
  if (status === "warn") return "#a6720b";
  return "#666";
}

function symbolFor(status) {
  if (status === "pass") return "✓";
  if (status === "fail") return "✗";
  if (status === "warn") return "⚠";
  return "·";
}

export default function CheckStatusStrip({ results, declaredChecks }) {
  const list = results || [];
  if (!declaredChecks?.length && !list.length) return <span className="hint">—</span>;

  // Index results by check_id for quick lookup; use declared check order when available.
  const byId = Object.fromEntries(list.map((r) => [r.check_id, r]));
  const order = declaredChecks?.length
    ? declaredChecks.map((c) => c.id)
    : list.map((r) => r.check_id);

  return (
    <span style={{ display: "inline-flex", gap: 4 }}>
      {order.map((id) => {
        const r = byId[id];
        const status = r?.status || "missing";
        return (
          <span
            key={id}
            title={`${id}: ${status}${r?.rationale ? ` — ${r.rationale}` : ""}`}
            style={{
              display: "inline-block",
              minWidth: 16,
              textAlign: "center",
              color: colorFor(status),
              fontWeight: 700,
              cursor: "help",
            }}
          >
            {symbolFor(status)}
          </span>
        );
      })}
    </span>
  );
}

export function rowHasFailure(row) {
  return (row.check_results || []).some((r) => r.status === "fail");
}
