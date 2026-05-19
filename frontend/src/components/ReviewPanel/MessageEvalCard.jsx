import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import EvalSetSelector from "../EvalSets/EvalSetSelector.jsx";
import AgentTypeSelector from "./AgentTypeSelector.jsx";
import ExpectedTrajectory from "./ExpectedTrajectory.jsx";
import InsightsPanel from "./InsightsPanel.jsx";
import JudgeReportCard from "./JudgeReportCard.jsx";
import PillarScorecard from "./PillarScorecard.jsx";

const LABEL_OPTIONS = ["good", "bad", "needs_improvement", "edge_case"];
const CASE_TYPE_OPTIONS = ["typical", "edge", "adversarial", "nsfw"];
const LAST_USED_KEY = "evalkit:lastUsedEvalSet";

export default function MessageEvalCard({ sessionId, message, suggestion, defaultAgentType }) {
  const [label, setLabel] = useState("good");
  const [caseType, setCaseType] = useState("typical");
  const [agentType, setAgentType] = useState(defaultAgentType || "text");
  const [remarks, setRemarks] = useState("");
  const [idealResponse, setIdealResponse] = useState("");
  const [evalSetNames, setEvalSetNames] = useState([]);
  const [trajectory, setTrajectory] = useState([]); // ExpectedTrajectoryStep[]
  const [pillarScores, setPillarScores] = useState({
    effectiveness: null,
    efficiency: null,
    robustness: null,
    safety: null,
    notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);
  const [savedEntryId, setSavedEntryId] = useState(null);
  const [playbookCapture, setPlaybookCapture] = useState(false);
  const [judging, setJudging] = useState(false);
  const [judgeErr, setJudgeErr] = useState(null);
  const [judgeOverall, setJudgeOverall] = useState(null);
  const [judgeSideEffect, setJudgeSideEffect] = useState(null);
  const [insights, setInsights] = useState(null);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [insightsErr, setInsightsErr] = useState(null);
  const [showInsights, setShowInsights] = useState(false);

  useEffect(() => {
    if (suggestion) setIdealResponse(suggestion);
  }, [suggestion]);

  // Auto-populate expected trajectory from the row's actual tool_trace on first
  // open. Reviewer can still reorder, mark steps forbidden/optional, or delete.
  // Skipped when:
  //   - reviewer has already edited the trajectory (length > 0)
  //   - the row has no tool_trace
  // LLM Judge overrides this later if it returns its own suggested_trajectory.
  useEffect(() => {
    if (trajectory.length > 0) return;
    const trace = message?.tool_trace;
    if (!Array.isArray(trace) || trace.length === 0) return;
    const seen = new Set();
    const dedupedSteps = [];
    for (const step of trace) {
      const name = (step?.name || "").trim();
      if (!name) continue;
      // Collapse adjacent duplicates (e.g. agent thinking-then-answer rolling
      // through the same agent name multiple times); keep distinct names in order.
      if (seen.has(name)) continue;
      seen.add(name);
      dedupedSteps.push({
        name,
        status: "required",
        order: dedupedSteps.length + 1,
        args_constraint: null,
      });
    }
    if (dedupedSteps.length > 0) setTrajectory(dedupedSteps);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [message?.message_id]);

  // 004 Phase F (FR-103): auto-check the playbook-capture checkbox when label='bad'.
  useEffect(() => {
    if (label === "bad") setPlaybookCapture(true);
  }, [label]);

  // Read last-used set name to default the selector.
  const defaultName = (() => {
    try {
      return localStorage.getItem(LAST_USED_KEY) || undefined;
    } catch {
      return undefined;
    }
  })();

  const runJudge = async () => {
    setJudging(true);
    setJudgeErr(null);
    try {
      const resp = await api.judge({ message_ids: [message.message_id] });
      const r = (resp.results || [])[0];
      const sx = (resp.side_effects || [])[0];
      if (r) setJudgeOverall(r);
      if (sx) {
        setJudgeSideEffect(sx);
        if (sx.suggested_expected_response) {
          setIdealResponse(sx.suggested_expected_response);
        }
        if (Array.isArray(sx.suggested_trajectory) && sx.suggested_trajectory.length > 0) {
          setTrajectory(sx.suggested_trajectory);
        }
        // 005 refactor: judge now drafts the pillar scorecard. Auto-fill
        // any pillar the reviewer hasn't already set; never overwrite.
        const draft = sx.pillar_scores_draft;
        if (draft) {
          setPillarScores((prev) => {
            const next = { ...prev };
            for (const k of ["effectiveness", "efficiency", "robustness", "safety"]) {
              if (next[k] == null && draft[k] != null) next[k] = draft[k];
            }
            if (!next.notes && draft.notes) next.notes = draft.notes;
            return next;
          });
        }
      }
    } catch (ex) {
      setJudgeErr(ex.message);
    } finally {
      setJudging(false);
    }
  };

  // 004 Phase E: feedback-driven prefill / auto-judge. Runs once per message.
  useEffect(() => {
    const fb = message.feedback;
    if (!fb) return;
    if (fb.is_positive) {
      setCaseType("typical");
      setLabel("good");
      if (!idealResponse) {
        const ao = message.agent_output;
        const txt =
          typeof ao === "string" ? ao : ao == null ? "" : JSON.stringify(ao, null, 2);
        if (txt) setIdealResponse(txt);
      }
    } else if (fb.is_negative) {
      setLabel("bad");
      if (!judgeOverall && !judging) {
        runJudge();
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [message.message_id]);

  const generateInsights = async () => {
    setInsightsLoading(true);
    setInsightsErr(null);
    setShowInsights(false);
    try {
      const resp = await api.generateInsights({
        message_id: message.message_id,
        agent_name: message.agent_name || null,
        agent_type: agentType,
        label,
        case_type: caseType,
        user_input: message.user_input || "",
        agent_output: message.agent_output ?? null,
        tool_trace: message.tool_trace || [],
        expected_response: idealResponse,
        remarks,
        judge_overall_rationale: judgeOverall?.rationale || "",
        judge_side_effect: judgeSideEffect || null,
        current_pillar_scores: pillarScores,
      });
      setInsights(resp);
      setShowInsights(true);
    } catch (ex) {
      setInsightsErr(ex.message);
    } finally {
      setInsightsLoading(false);
    }
  };

  const applyPlaybookSuggestion = async (sugg) => {
    if (!message.agent_name) {
      throw new Error("Requires agent_name on the row");
    }
    await api.createPlaybookEntry({
      agent_name: message.agent_name,
      rationale: sugg.rationale,
      confidence: sugg.confidence || "medium",
      source_eval_entry_id: savedEntryId || null,
    });
  };

  const canSave =
    !saving && idealResponse.trim().length > 0 && evalSetNames.length > 0;

  const addToEvalSet = async () => {
    setSaving(true);
    setStatus(null);
    try {
      const body = {
        message_id: message.message_id,
        session_id: sessionId,
        agent_name: message.agent_name,
        output_type: message.output_type,
        case_type: caseType,
        agent_type: agentType,
        pillar_scores: pillarScores,
        captured: {
          user_input: message.user_input || "",
          agent_output: message.agent_output ?? null,
          tool_trace: message.tool_trace || [],
          declared: message.declared || {},
        },
        reviewer: {
          expected_response: idealResponse,
          expected_trajectory: trajectory,
          // Legacy fields kept blank — the backend computes them from trajectory if needed.
          expected_tools: { required: [], forbidden: [], arg_constraints: [], ordered: false },
          label,
          remarks,
        },
        llm_suggestion: judgeSideEffect
          ? {
              provider: "azure_anthropic",
              schema_version: 2,
              overall_score: judgeOverall?.score ?? null,
              overall_rationale: judgeOverall?.rationale ?? "",
              suggested_expected_response: judgeSideEffect.suggested_expected_response || "",
              suggested_trajectory: judgeSideEffect.suggested_trajectory || [],
              tool_response_interpretation: judgeSideEffect.tool_response_interpretation || null,
              trajectory_efficiency: judgeSideEffect.trajectory_efficiency || null,
              robustness: judgeSideEffect.robustness || null,
              rag_quality: judgeSideEffect.rag_quality ?? null,
            }
          : null,
        check_snapshot: message.check_results || [],
        dataset_names: evalSetNames,
        playbook_capture: playbookCapture,
        playbook_confidence: label === "bad" ? "high" : "medium",
      };
      const resp = await api.createEvalSetEntry(body);
      setSavedEntryId(resp.id);
      try {
        if (evalSetNames[0]) localStorage.setItem(LAST_USED_KEY, evalSetNames[0]);
      } catch {
        /* ignore */
      }
      setStatus({
        ok: true,
        msg: `Added to ${evalSetNames.join(", ")} (${resp.id.slice(0, 8)}…)`,
      });
    } catch (ex) {
      setStatus({ ok: false, msg: ex.message });
    } finally {
      setSaving(false);
    }
  };

  const blockedReason = !idealResponse.trim()
    ? "Write an expected response first."
    : evalSetNames.length === 0
    ? "Choose or create an eval set."
    : null;

  return (
    <div className="eval-card">
      <div
        className="hint"
        style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
      >
        <span>
          Message {message.message_id.slice(0, 16)}… · {message.output_type}
        </span>
        <button
          className="btn secondary"
          style={{ padding: "2px 8px", fontSize: 12 }}
          disabled={judging}
          onClick={runJudge}
        >
          {judging ? "Judging…" : "⚖️ LLM Judge"}
        </button>
      </div>
      {judgeErr && <p className="status err">{judgeErr}</p>}
      <JudgeReportCard overall={judgeOverall} sideEffect={judgeSideEffect} />

      <div style={{ display: "flex", gap: 8 }}>
        <div style={{ flex: 1 }}>
          <label>Case type</label>
          <select
            value={caseType}
            onChange={(e) => setCaseType(e.target.value)}
            style={{ width: "100%" }}
          >
            {CASE_TYPE_OPTIONS.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </div>
        <div style={{ flex: 1 }}>
          <label>Agent type</label>
          <AgentTypeSelector value={agentType} onChange={setAgentType} />
        </div>
      </div>

      <label>Label</label>
      <select value={label} onChange={(e) => setLabel(e.target.value)}>
        {LABEL_OPTIONS.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>

      <label>Remarks</label>
      <textarea value={remarks} onChange={(e) => setRemarks(e.target.value)} />

      <label>
        Expected response{" "}
        {(suggestion || judgeSideEffect?.suggested_expected_response) && (
          <span className="hint">(AI-suggested, editable)</span>
        )}
      </label>
      <textarea
        value={idealResponse}
        onChange={(e) => setIdealResponse(e.target.value)}
        placeholder="The response a strong agent should have produced…"
      />

      <label>
        Expected trajectory{" "}
        <span className="hint">(drag to reorder · click status pill to cycle)</span>
      </label>
      <ExpectedTrajectory value={trajectory} onChange={setTrajectory} />

      <label>
        Pillar scores{" "}
        <span className="hint">
          (Effectiveness · Efficiency · Robustness · Safety, 1–5 · LLM Judge auto-fills empty cells)
        </span>
      </label>
      <PillarScorecard value={pillarScores} onChange={setPillarScores} />

      <label>
        Eval set(s) <span className="hint">(required)</span>
      </label>
      <EvalSetSelector
        value={evalSetNames}
        onChange={setEvalSetNames}
        defaultName={defaultName}
      />

      <label
        style={{
          display: "flex",
          alignItems: "center",
          gap: 6,
          fontSize: 12,
          marginTop: 8,
          fontWeight: "normal",
        }}
      >
        <input
          type="checkbox"
          checked={playbookCapture}
          onChange={(e) => setPlaybookCapture(e.target.checked)}
          disabled={!message.agent_name}
        />
        <span>
          Add this rationale to <strong>Eval Playbook</strong>
          {message.agent_name ? <> for <code>{message.agent_name}</code></> : null}
          {!message.agent_name && (
            <span className="hint" style={{ marginLeft: 4 }}>
              (disabled — no agent_name on this row)
            </span>
          )}
        </span>
      </label>

      <div className="actions">
        <button
          className="btn primary"
          disabled={!canSave}
          onClick={addToEvalSet}
          title={blockedReason || "Save this curated entry to the selected eval set(s)"}
        >
          {saving
            ? "Saving…"
            : savedEntryId
            ? "➕ Add another"
            : "➕ Add to eval set"}
        </button>
        <button
          className="btn secondary"
          disabled={insightsLoading}
          onClick={generateInsights}
          title="Run a single LLM call that proposes a playbook entry, prompt suggestion, and pillar scores"
        >
          {insightsLoading ? "Generating…" : "✨ Generate Insights"}
        </button>
        {blockedReason && !status && (
          <span className="hint">{blockedReason}</span>
        )}
        {status && (
          <span className={`status ${status.ok ? "ok" : "err"}`}>{status.msg}</span>
        )}
      </div>
      {insightsErr && <p className="status err">{insightsErr}</p>}
      {!insightsErr && insights && !showInsights && (
        <p className="hint" style={{ marginTop: 4 }}>
          Insights ready —{" "}
          <button
            className="btn secondary"
            style={{ fontSize: 11, padding: "1px 8px" }}
            onClick={() => setShowInsights(true)}
          >
            Reopen
          </button>
        </p>
      )}
      {showInsights && (
        <InsightsPanel
          insights={insights}
          agentName={message.agent_name}
          sourceEvalEntryId={savedEntryId}
          onApplyPlaybook={applyPlaybookSuggestion}
          onClose={() => setShowInsights(false)}
        />
      )}
    </div>
  );
}
