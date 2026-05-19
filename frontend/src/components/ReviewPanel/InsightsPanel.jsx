/**
 * 005 Phase I — Generate Insights modal.
 *
 * Two editable sections:
 *   1. Playbook suggestion  — Save ⇒ creates a playbook entry.
 *   2. Prompt suggestion    — Save ⇒ persists a prompt_suggestions row in
 *                             status='proposed'. NEVER auto-pushes the diff
 *                             to a live agent.
 *
 * Reviewer can edit every text field and pick a confidence before saving.
 *
 * Pillar scoring is now handled directly by LLM Judge (see judge_v2's
 * pillar_scores_draft side-effect). Run the ⚖️ LLM Judge button to fill
 * empty pillar cells on the scorecard.
 */

import { useEffect, useState } from "react";
import { api } from "../../api/client.js";

const CONFIDENCE_OPTIONS = ["high", "medium", "low"];

export default function InsightsPanel({
  insights,
  agentName,
  sourceEvalEntryId,
  onApplyPlaybook,
  onClose,
}) {
  // Local editable copies of the LLM draft.
  const [pbRationale, setPbRationale]   = useState("");
  const [pbConfidence, setPbConfidence] = useState("medium");

  const [prRationale, setPrRationale]   = useState("");
  const [prDiff, setPrDiff]             = useState("");
  const [prConfidence, setPrConfidence] = useState("medium");

  const [savingPlaybook, setSavingPlaybook] = useState(false);
  const [playbookSaved, setPlaybookSaved]   = useState(false);
  const [playbookErr, setPlaybookErr]       = useState(null);

  const [savingPrompt, setSavingPrompt]   = useState(false);
  const [promptSavedId, setPromptSavedId] = useState(null);
  const [promptErr, setPromptErr]         = useState(null);

  // Reset local state every time a new insights payload arrives.
  useEffect(() => {
    if (!insights) return;
    const ps = insights.playbook_suggestion || {};
    const pr = insights.prompt_suggestion || {};
    setPbRationale(ps.rationale || "");
    setPbConfidence(ps.confidence || "medium");
    setPrRationale(pr.rationale || "");
    setPrDiff(pr.suggested_diff || "");
    setPrConfidence(pr.confidence || "medium");
    setPlaybookSaved(false);
    setPlaybookErr(null);
    setPromptSavedId(null);
    setPromptErr(null);
  }, [insights]);

  if (!insights) return null;

  const promptApplicable = !!(insights.prompt_suggestion?.applicable);

  const savePlaybook = async () => {
    setSavingPlaybook(true);
    setPlaybookErr(null);
    try {
      await onApplyPlaybook?.({
        rationale: pbRationale,
        confidence: pbConfidence,
      });
      setPlaybookSaved(true);
    } catch (ex) {
      setPlaybookErr(ex.message);
    } finally {
      setSavingPlaybook(false);
    }
  };

  const savePromptSuggestion = async () => {
    setSavingPrompt(true);
    setPromptErr(null);
    try {
      const saved = await api.createPromptSuggestion({
        agent_name: agentName,
        source_eval_entry_id: sourceEvalEntryId || null,
        rationale: prRationale,
        suggested_diff: prDiff,
        confidence: prConfidence,
      });
      setPromptSavedId(saved.id);
    } catch (ex) {
      setPromptErr(ex.message);
    } finally {
      setSavingPrompt(false);
    }
  };

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.45)",
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        zIndex: 1000,
        padding: "5vh 16px",
        overflowY: "auto",
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "min(720px, 96vw)",
          background: "#fff",
          borderRadius: 8,
          padding: 18,
          boxShadow: "0 12px 40px rgba(0,0,0,0.25)",
          fontSize: 13,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", marginBottom: 8 }}>
          <strong style={{ fontSize: 15 }}>✨ Generated Insights</strong>
          <span className="hint" style={{ marginLeft: 8 }}>
            edit before saving — nothing ships to a live agent
          </span>
          <div style={{ flex: 1 }} />
          <button
            onClick={onClose}
            style={{
              background: "none",
              border: "none",
              fontSize: 22,
              cursor: "pointer",
              lineHeight: 1,
            }}
            title="Close"
          >
            ×
          </button>
        </div>

        {/* 1. Playbook suggestion */}
        <Section title="Playbook entry suggestion" hint="durable per-agent wisdom">
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <label style={{ fontSize: 12 }}>Confidence</label>
            <ConfidenceSelect value={pbConfidence} onChange={setPbConfidence} />
          </div>
          <textarea
            value={pbRationale}
            onChange={(e) => setPbRationale(e.target.value)}
            rows={3}
            style={{ width: "100%", fontSize: 13 }}
            placeholder="Durable, agent-wide rule of thumb derived from this turn…"
          />
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 4 }}>
            {!playbookSaved ? (
              <button
                className="btn primary"
                disabled={savingPlaybook || !agentName || !pbRationale.trim()}
                onClick={savePlaybook}
                title={
                  !agentName
                    ? "Requires agent_name on the row"
                    : !pbRationale.trim()
                    ? "Rationale is required"
                    : "Add to Eval Playbook"
                }
              >
                {savingPlaybook ? "Saving…" : "Add to Playbook"}
              </button>
            ) : (
              <span className="status ok">Added to Playbook</span>
            )}
            {playbookErr && <span className="status err">{playbookErr}</span>}
          </div>
        </Section>

        {/* 2. Prompt suggestion */}
        <Section
          title="System-prompt suggestion"
          hint="reviewer-only — never auto-applied to a live agent"
        >
          {!promptApplicable ? (
            <p className="hint">
              Not applicable for this turn (label is not "bad" and no pillar score is ≤ 2).
            </p>
          ) : (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                <label style={{ fontSize: 12 }}>Confidence</label>
                <ConfidenceSelect value={prConfidence} onChange={setPrConfidence} />
              </div>
              <label style={{ fontSize: 12 }}>Rationale</label>
              <textarea
                value={prRationale}
                onChange={(e) => setPrRationale(e.target.value)}
                rows={2}
                style={{ width: "100%", fontSize: 13 }}
                placeholder="Why a system-prompt change would help…"
              />
              <label style={{ fontSize: 12, marginTop: 6, display: "block" }}>
                Suggested diff
              </label>
              <textarea
                value={prDiff}
                onChange={(e) => setPrDiff(e.target.value)}
                rows={8}
                style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }}
                placeholder="+ When the user prompt mentions multiple objects, ALWAYS …"
              />
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 4 }}>
                {!promptSavedId ? (
                  <button
                    className="btn primary"
                    disabled={
                      savingPrompt ||
                      !agentName ||
                      !prRationale.trim() ||
                      !prDiff.trim()
                    }
                    onClick={savePromptSuggestion}
                    title={
                      !agentName
                        ? "Requires agent_name on the row"
                        : !prRationale.trim() || !prDiff.trim()
                        ? "Rationale and diff are required"
                        : "Save as proposed prompt suggestion"
                    }
                  >
                    {savingPrompt ? "Saving…" : "Save as proposed"}
                  </button>
                ) : (
                  <span className="status ok">
                    Saved ({promptSavedId.slice(0, 8)}…)
                  </span>
                )}
                {promptErr && <span className="status err">{promptErr}</span>}
              </div>
            </>
          )}
        </Section>

        <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 12 }}>
          <button className="btn secondary" onClick={onClose}>
            Done
          </button>
        </div>
      </div>
    </div>
  );
}

function Section({ title, hint, children }) {
  return (
    <div
      style={{
        marginTop: 12,
        padding: 10,
        border: "1px solid #e0e3eb",
        borderRadius: 6,
        background: "#fafbff",
      }}
    >
      <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>
        {title}{" "}
        {hint && (
          <span className="hint" style={{ fontWeight: 400 }}>
            · {hint}
          </span>
        )}
      </div>
      <div>{children}</div>
    </div>
  );
}

function ConfidenceSelect({ value, onChange }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{ fontSize: 12 }}
    >
      {CONFIDENCE_OPTIONS.map((c) => (
        <option key={c} value={c}>
          {c}
        </option>
      ))}
    </select>
  );
}
