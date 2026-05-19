/**
 * 005 Phase I — small dropdown that lets the reviewer override the resolved
 * agent type for a single eval entry. Displayed inline in MessageEvalCard.
 */

const AGENT_TYPES = [
  { value: "text",             label: "Text" },
  { value: "rag",              label: "RAG" },
  { value: "multimodal_image", label: "Multimodal · Image" },
  { value: "multimodal_3d",    label: "Multimodal · 3D" },
  { value: "multimodal_audio", label: "Multimodal · Audio" },
  { value: "tool_using",       label: "Tool-using" },
];

export default function AgentTypeSelector({ value, onChange, defaultValue }) {
  const v = value || defaultValue || "text";
  return (
    <select
      value={v}
      onChange={(e) => onChange(e.target.value)}
      style={{ fontFamily: "monospace", fontSize: 12 }}
    >
      {AGENT_TYPES.map((t) => (
        <option key={t.value} value={t.value}>
          {t.label}
        </option>
      ))}
    </select>
  );
}
