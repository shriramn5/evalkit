import ToolTraceTimeline from "./ToolTraceTimeline.jsx";

function renderAgentText(out) {
  if (out == null) return "";
  if (typeof out === "string") return out;
  if (typeof out === "object" && typeof out.text === "string") return out.text;
  // Fall back to a readable JSON rendering when the platform's agent_output
  // is a non-standard shape (e.g., a list of event objects).
  try {
    return JSON.stringify(out, null, 2);
  } catch {
    return String(out);
  }
}

function AgentOutput({ message }) {
  const { output_type, agent_output } = message;
  if (output_type === "text") {
    return <div className="agent-text">{renderAgentText(agent_output)}</div>;
  }
  if (output_type === "image_2d") {
    return (
      <img
        className="agent-image"
        src={`/api/attachments?url=${encodeURIComponent(agent_output?.image_url || "")}`}
        alt={agent_output?.caption || "agent image"}
      />
    );
  }
  if (output_type === "model_3d") {
    return (
      <a
        className="model-3d"
        href={`/api/attachments?url=${encodeURIComponent(agent_output?.model_url || "")}`}
        target="_blank"
        rel="noreferrer"
      >
        3D model: {agent_output?.format || "open"}
      </a>
    );
  }
  return <pre>{JSON.stringify(agent_output, null, 2)}</pre>;
}

export default function SessionConversation({ messages, selected, onToggle }) {
  return (
    <div>
      {messages.map((m) => (
        <div key={m.message_id} className="turn">
          <div className="meta">
            {m.timestamp} · {m.agent_name} · {m.output_type}
          </div>
          <div className="user">👤 {m.user_input}</div>
          <AgentOutput message={m} />
          {Array.isArray(m.tool_trace) && m.tool_trace.length > 0 && (
            <details style={{ margin: "8px 0" }}>
              <summary className="hint">Tool trace ({m.tool_trace.length} step{m.tool_trace.length === 1 ? "" : "s"})</summary>
              <ToolTraceTimeline trace={m.tool_trace} />
            </details>
          )}
          {Array.isArray(m.check_results) && m.check_results.length > 0 && (
            <details style={{ margin: "8px 0" }}>
              <summary className="hint">
                Checks: {m.check_results.filter((r) => r.status === "fail").length} failing /
                {" "}{m.check_results.filter((r) => r.status === "warn").length} warn /
                {" "}{m.check_results.filter((r) => r.status === "pass").length} pass
              </summary>
              <ul style={{ paddingLeft: 18 }}>
                {m.check_results.map((r) => (
                  <li key={r.check_id} style={{ fontSize: 13 }}>
                    <strong>{r.check_id}</strong>:{" "}
                    <span style={{ color: r.status === "fail" ? "#b3261e" : r.status === "warn" ? "#a6720b" : "#1e7c3a" }}>
                      {r.status}
                    </span>
                    {r.rationale ? <span className="hint"> — {r.rationale}</span> : null}
                  </li>
                ))}
              </ul>
            </details>
          )}
          {Array.isArray(m.attachments) && m.attachments.length > 0 && (
            <ul>
              {m.attachments.map((a, i) => (
                <li key={i}>
                  <a
                    href={`/api/attachments?url=${encodeURIComponent(a.url)}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {a.name || a.url}
                  </a>
                </li>
              ))}
            </ul>
          )}
          <div className="select-row">
            <input
              id={`sel-${m.message_id}`}
              type="checkbox"
              checked={selected.has(m.message_id)}
              onChange={() => onToggle(m.message_id)}
            />
            <label htmlFor={`sel-${m.message_id}`}>Select this message for evaluation</label>
          </div>
        </div>
      ))}
    </div>
  );
}
