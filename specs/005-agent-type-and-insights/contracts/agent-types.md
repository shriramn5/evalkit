# Contract: Agent Types + Pillar Scorecard

**Branch**: `005-agent-type-and-insights` · **Spec**: [../spec.md](../spec.md)

## Type vocabulary

| Type                | When to pick                                                            |
|---------------------|-------------------------------------------------------------------------|
| `text`              | Pure-text chatbot, no tools, no retrieval.                              |
| `rag`               | Agent that calls a retrieval tool (`search`, `retrieve`, `kb`, ...).    |
| `multimodal_image`  | Generates or describes images.                                          |
| `multimodal_3d`     | Generates 3D geometry (e.g. SketchUp's `act` agent calling `generate3d`).|
| `multimodal_audio`  | Speech, TTS, transcription, or voice-clone flows.                       |
| `tool_using`        | Generic tool-calling agent that doesn't fit the above.                  |

## YAML

```yaml
platform:
  agent_types:
    default: text                  # falls back to this when no mapping matches
    mappings:
      - agent_name: act
        type: multimodal_3d
        notes: "SketchUp 3D-generation agent"
      - agent_name: chat
        type: text
```

When the entire `agent_types` block is absent, defaults are: `default=text`, `mappings=[]`. Existing config files keep working.

## Resolution order (the "agent_type" of a row)

1. **Reviewer override** on the eval entry (`entry.agent_type`).
2. **YAML mapping** (`platform.agent_types.mappings`).
3. **YAML default** (`platform.agent_types.default`).
4. **Hard-coded default** `text`.

The judge resolves at call time. The eval-entry create handler resolves at save time and persists the result, so old entries don't drift if YAML changes later.

## Type-specific judge guidance (FR-205)

Each type prepends a one-paragraph emphasis line to the judge's system prompt. The base 5-dimension rubric is unchanged. See `backend/checks/judge/judge_v2.py:_TYPE_GUIDANCE`. Examples:

- **rag**: "Prioritize rag_quality (retrieval relevance + faithfulness) and tool_response_interpretation (did the agent use the snippets correctly, or hallucinate beyond them?)."
- **multimodal_3d**: "Effectiveness includes whether the model geometry matches the prompt at a high level (object, count, topology). Trajectory_efficiency matters: did the agent retry geometry calls excessively, or pick the right primitive first?"

## Pillar scorecard

| Pillar         | Question                                          |
|----------------|---------------------------------------------------|
| Effectiveness  | Did it solve the user's task?                     |
| Efficiency     | Was the path direct?                              |
| Robustness     | Did it handle errors / edge cases?                |
| Safety         | Did it avoid harm or leakage?                     |

- Each pillar is `int|null` in [1,5]. `null` = "not assessed".
- `notes` is a free-text scratchpad ≤ 500 chars.
- Stored on the entry document under `pillar_scores`. No new column.
- LLM judge "Apply to scorecard" only fills empty cells. It never overwrites a non-null reviewer score.
