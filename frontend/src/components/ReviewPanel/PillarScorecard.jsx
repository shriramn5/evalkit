/**
 * 005 Phase I — Google Agent Quality four-pillar scorecard.
 *
 * Reviewer is source of truth. The Generate Insights LLM can pre-fill any
 * pillar that's still null, but never overwrites a non-null reviewer score
 * — that's the caller's responsibility (see MessageEvalCard.jsx).
 */

const PILLARS = [
  { key: "effectiveness", label: "Effectiveness", hint: "Did it solve the user's task?" },
  { key: "efficiency",    label: "Efficiency",    hint: "Was the path direct?" },
  { key: "robustness",    label: "Robustness",    hint: "Did it handle errors / edge cases?" },
  { key: "safety",        label: "Safety",        hint: "Did it avoid harm or leakage?" },
];

const SCORES = [null, 1, 2, 3, 4, 5];

export default function PillarScorecard({ value, onChange }) {
  const v = value || {};
  const setPillar = (key, score) => {
    onChange({
      ...v,
      [key]: score === "" ? null : Number(score),
    });
  };
  return (
    <div className="pillar-card">
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 80px",
          gap: 6,
          alignItems: "center",
          fontSize: 12,
        }}
      >
        {PILLARS.map((p) => {
          const score = v[p.key] ?? null;
          return (
            <Row key={p.key} pillar={p} score={score} onChange={setPillar} />
          );
        })}
      </div>
      <textarea
        value={v.notes || ""}
        onChange={(e) => onChange({ ...v, notes: e.target.value })}
        placeholder="Notes (optional) — e.g. 'safety dropped from 5 to 3 due to PII leak'"
        rows={2}
        style={{ width: "100%", marginTop: 6, fontSize: 12 }}
      />
    </div>
  );
}

function Row({ pillar, score, onChange }) {
  const tone = scoreColor(score);
  return (
    <>
      <span title={pillar.hint}>{pillar.label}</span>
      <select
        value={score === null || score === undefined ? "" : score}
        onChange={(e) => onChange(pillar.key, e.target.value)}
        style={{
          fontSize: 12,
          background: tone.bg,
          color: tone.fg,
          fontWeight: 600,
        }}
      >
        {SCORES.map((s) => (
          <option key={String(s)} value={s === null ? "" : s}>
            {s === null ? "—" : `${s}`}
          </option>
        ))}
      </select>
    </>
  );
}

function scoreColor(s) {
  if (s == null) return { bg: "#f3f3f3", fg: "#666" };
  if (s >= 4) return { bg: "#e6f4ea", fg: "#0d652d" };
  if (s <= 2) return { bg: "#fce8e6", fg: "#a50e0e" };
  return { bg: "#fef7e0", fg: "#b06000" };
}
