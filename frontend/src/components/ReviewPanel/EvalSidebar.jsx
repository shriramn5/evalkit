import { getRuntimeConfig } from "../../config.js";
import MessageEvalCard from "./MessageEvalCard.jsx";

export default function EvalSidebar({
  sessionId,
  messages,
  selected,
  suggestions,
  sessionSummary,
  analyzing,
  analyzeErr,
  onAnalyze,
}) {
  const cfg = getRuntimeConfig();
  const selectedMessages = messages.filter((m) => selected.has(m.message_id));
  return (
    <div>
      <div style={{ padding: "16px 16px 0" }}>
        <h3>Evaluate {selectedMessages.length} selected</h3>
        {cfg?.llm_enabled && (
          <>
            <button className="btn primary" disabled={analyzing} onClick={onAnalyze}>
              {analyzing ? "Summarizing…" : "📝 Summarize"}
            </button>
            {analyzeErr && <p className="status err">{analyzeErr}</p>}
            {sessionSummary && (
              <div style={{ marginTop: 12, fontSize: 13 }}>
                <strong>Session summary:</strong>
                <div className="hint" style={{ whiteSpace: "pre-wrap" }}>
                  {sessionSummary}
                </div>
              </div>
            )}
          </>
        )}
      </div>
      {selectedMessages.length === 0 && (
        <p className="hint" style={{ padding: 16 }}>
          Select messages in the transcript to start annotating.
        </p>
      )}
      {selectedMessages.map((m) => (
        <MessageEvalCard
          key={m.message_id}
          sessionId={sessionId}
          message={m}
          suggestion={suggestions[m.message_id]}
        />
      ))}
    </div>
  );
}
