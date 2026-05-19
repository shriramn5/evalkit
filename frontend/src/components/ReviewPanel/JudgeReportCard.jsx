/**
 * JudgeReportCard — renders the v2 LLM Judge result.
 *
 * Props:
 *   overall: {score, rationale, status} | null     // top-level summary
 *   sideEffect: {                                  // per-message side-effect block
 *     tool_response_interpretation: {status, score, rationale} | null,
 *     trajectory_efficiency:        {...} | null,
 *     robustness:                   {...} | null,
 *     rag_quality:                  {...} | null,  // null = no retrieval steps
 *   } | null
 *
 * Designed to render gracefully when only a subset of dimensions is present.
 */

const DIMENSIONS = [
  { key: "tool_response_interpretation", label: "Tool-response interpretation" },
  { key: "trajectory_efficiency",        label: "Trajectory efficiency" },
  { key: "robustness",                   label: "Robustness" },
  { key: "rag_quality",                  label: "RAG quality" },
];

function statusColor(status) {
  if (status === "fail") return "var(--err-bg)";
  if (status === "warn") return "var(--warn-bg)";
  if (status === "pass") return "var(--ok-bg)";
  return "transparent";
}

function statusGlyph(status) {
  if (status === "fail") return "✗";
  if (status === "warn") return "⚠";
  if (status === "pass") return "✓";
  return "·";
}

export default function JudgeReportCard({ overall, sideEffect }) {
  if (!overall && !sideEffect) return null;

  return (
    <div style={{ marginTop: 6 }}>
      {overall && (
        <div
          style={{
            padding: 8,
            background: statusColor(overall.status),
            borderRadius: 4,
            fontSize: 13,
          }}
        >
          <strong>
            LLM Judge — overall: {overall.score ?? "?"}/5 ({overall.status})
          </strong>
          <div className="hint" style={{ marginTop: 2 }}>
            {overall.rationale}
          </div>
        </div>
      )}

      {sideEffect && (
        <div style={{ marginTop: 6, display: "grid", gap: 4 }}>
          {DIMENSIONS.map(({ key, label }) => {
            const dim = sideEffect[key];
            // rag_quality:null is the explicit "no retrieval steps" signal — collapse the row.
            if (key === "rag_quality" && dim === null) {
              return (
                <div
                  key={key}
                  className="hint"
                  style={{ fontSize: 12, padding: "2px 6px", opacity: 0.7 }}
                >
                  RAG quality: <em>n/a (no retrieval in trajectory)</em>
                </div>
              );
            }
            if (!dim) return null;
            return (
              <div
                key={key}
                style={{
                  padding: "4px 8px",
                  background: statusColor(dim.status),
                  borderRadius: 4,
                  fontSize: 12,
                  display: "flex",
                  gap: 8,
                  alignItems: "flex-start",
                }}
              >
                <span style={{ minWidth: 16, fontWeight: 700 }}>
                  {statusGlyph(dim.status)}
                </span>
                <span style={{ minWidth: 200, fontWeight: 600 }}>
                  {label}
                  {dim.score != null ? ` · ${dim.score}/5` : ""}
                </span>
                <span className="hint" style={{ flex: 1 }}>
                  {dim.rationale || "—"}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
