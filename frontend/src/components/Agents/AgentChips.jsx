/**
 * 005 — Clickable agent chips. Used by Playbook + Agents pages so reviewers
 * don't have to remember the agent_name string before they can see anything.
 *
 * Props:
 *   agents: Array<{ agent_name, playbook_active, playbook_total,
 *                   prompt_proposed, prompt_total }>
 *   selected: string
 *   onSelect: (name: string) => void
 *   show: "playbook" | "prompt" | "both"   // which counter to render
 */

export default function AgentChips({ agents, selected, onSelect, show = "both" }) {
  if (!agents || agents.length === 0) {
    return (
      <p className="hint" style={{ marginTop: 4 }}>
        No agents have any saved entries yet. Save a playbook entry or a prompt
        suggestion from the eval card to populate this list.
      </p>
    );
  }
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 4 }}>
      {agents.map((a) => {
        const isSel = a.agent_name === selected;
        const counts = [];
        if (show === "playbook" || show === "both") {
          counts.push(`${a.playbook_active} pb`);
        }
        if (show === "prompt" || show === "both") {
          if (a.prompt_proposed > 0) counts.push(`${a.prompt_proposed} proposed`);
          else counts.push(`${a.prompt_total} ps`);
        }
        return (
          <button
            key={a.agent_name}
            onClick={() => onSelect(a.agent_name)}
            style={{
              border: "1px solid",
              borderColor: isSel ? "#1967d2" : "#ccc",
              background: isSel ? "#e8f0fe" : "#fff",
              color: isSel ? "#1967d2" : "#333",
              borderRadius: 14,
              padding: "2px 10px",
              fontSize: 12,
              cursor: "pointer",
              fontFamily: "monospace",
            }}
          >
            <strong>{a.agent_name}</strong>{" "}
            <span style={{ color: "#666", fontFamily: "inherit" }}>
              · {counts.join(" · ")}
            </span>
          </button>
        );
      })}
    </div>
  );
}
