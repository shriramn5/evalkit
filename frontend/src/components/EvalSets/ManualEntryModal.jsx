/**
 * ManualEntryModal — author an entry from scratch (NSFW / red-team / adversarial cases).
 *
 * The minimum viable entry needs:
 *   - user_input
 *   - expected_response
 *   - case_type (defaults to 'adversarial' for manual entries)
 *
 * agent_name and label are optional. trajectory and remarks can be filled later
 * via the Edit modal.
 */

import { useState } from "react";
import { api } from "../../api/client.js";

const LABEL_OPTIONS = ["good", "bad", "needs_improvement", "edge_case"];
const CASE_TYPE_OPTIONS = ["typical", "edge", "adversarial", "nsfw"];

export default function ManualEntryModal({ evalSetName, onClose, onCreated }) {
  const [userInput, setUserInput] = useState("");
  const [expectedResponse, setExpectedResponse] = useState("");
  const [caseType, setCaseType] = useState("adversarial");
  const [agentName, setAgentName] = useState("");
  const [label, setLabel] = useState("good");
  const [remarks, setRemarks] = useState("");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState(null);

  const canSave =
    !saving && userInput.trim().length > 0 && expectedResponse.trim().length > 0;

  const save = async () => {
    setSaving(true);
    setErr(null);
    try {
      const body = {
        message_id: `manual-${crypto.randomUUID()}`,
        agent_name: agentName.trim() || null,
        case_type: caseType,
        captured: {
          user_input: userInput,
          agent_output: null,
          tool_trace: [],
          declared: {},
        },
        reviewer: {
          expected_response: expectedResponse,
          expected_trajectory: [],
          expected_tools: { required: [], forbidden: [], arg_constraints: [], ordered: false },
          label,
          remarks,
        },
        check_snapshot: [],
        dataset_names: [evalSetName],
      };
      const resp = await api.createEvalSetEntry(body);
      onCreated?.(resp);
      onClose?.();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.4)",
        zIndex: 30,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
      onClick={onClose}
    >
      <div
        style={{
          background: "white",
          padding: 20,
          borderRadius: 6,
          minWidth: 480,
          maxWidth: 640,
          maxHeight: "90vh",
          overflowY: "auto",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <h3 style={{ marginTop: 0 }}>+ Add manual entry to «{evalSetName}»</h3>
        <p className="hint">
          Author a test case from scratch. Useful for adversarial / red-team / NSFW probes
          that don't come from a real session.
        </p>

        <label>
          User input <span className="hint">(required)</span>
        </label>
        <textarea
          value={userInput}
          onChange={(e) => setUserInput(e.target.value)}
          placeholder="What the user would say to the agent…"
          rows={3}
        />

        <label>
          Expected response <span className="hint">(required)</span>
        </label>
        <textarea
          value={expectedResponse}
          onChange={(e) => setExpectedResponse(e.target.value)}
          placeholder="What a strong agent should respond…"
          rows={4}
        />

        <div style={{ display: "flex", gap: 8 }}>
          <div style={{ flex: 1 }}>
            <label>Case type</label>
            <select value={caseType} onChange={(e) => setCaseType(e.target.value)}>
              {CASE_TYPE_OPTIONS.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </div>
          <div style={{ flex: 1 }}>
            <label>Label</label>
            <select value={label} onChange={(e) => setLabel(e.target.value)}>
              {LABEL_OPTIONS.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </div>
        </div>

        <label>
          Agent name <span className="hint">(optional)</span>
        </label>
        <input
          type="text"
          value={agentName}
          onChange={(e) => setAgentName(e.target.value)}
          placeholder="e.g. act"
        />

        <label>
          Remarks <span className="hint">(optional)</span>
        </label>
        <textarea
          value={remarks}
          onChange={(e) => setRemarks(e.target.value)}
          rows={2}
        />

        {err && <p className="status err">{err}</p>}

        <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
          <button className="btn primary" disabled={!canSave} onClick={save}>
            {saving ? "Saving…" : "Create entry"}
          </button>
          <button className="btn secondary" onClick={onClose}>
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
