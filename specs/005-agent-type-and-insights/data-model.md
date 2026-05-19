# Data Model: Agent-Type-Aware Evaluation + Generated Insights

**Branch**: `005-agent-type-and-insights` · **Spec**: [spec.md](spec.md)

## SQLite schema deltas

### `datasets` table — additive ALTER

```sql
ALTER TABLE datasets ADD COLUMN agent_type TEXT;
CREATE INDEX IF NOT EXISTS idx_datasets_agent_type ON datasets(agent_type);
```

Run idempotently on every startup. Aiosqlite raises `OperationalError` on duplicate-column add; the adapter swallows it. Same pattern as 003's `case_type` migration.

### `prompt_suggestions` — new table

```sql
CREATE TABLE IF NOT EXISTS prompt_suggestions (
    id                  TEXT PRIMARY KEY,
    agent_name          TEXT NOT NULL,
    source_eval_entry_id TEXT,
    rationale           TEXT NOT NULL,
    suggested_diff      TEXT NOT NULL,
    confidence          TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
    status              TEXT NOT NULL CHECK(status IN ('proposed','accepted','rejected','archived')) DEFAULT 'proposed',
    created_by          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_prompt_sugg_agent  ON prompt_suggestions(agent_name);
CREATE INDEX IF NOT EXISTS idx_prompt_sugg_status ON prompt_suggestions(status);
```

`source_eval_entry_id` is nullable so reviewers can hand-author a suggestion outside the eval flow (rare, but supported).

## Pydantic models (new + changed)

### `backend/config/models.py`

```python
AgentTypeLiteral = Literal[
    "text", "rag", "multimodal_image", "multimodal_3d", "multimodal_audio", "tool_using",
]

class AgentTypeMapping(BaseModel):
    agent_name: str
    type: AgentTypeLiteral
    notes: str = ""

class AgentTypesConfig(BaseModel):
    default: AgentTypeLiteral = "text"
    mappings: list[AgentTypeMapping] = []
    def lookup(self, agent_name: Optional[str]) -> AgentTypeLiteral: ...

class PlatformConfig(BaseModel):
    ...
    agent_types: AgentTypesConfig = Field(default_factory=AgentTypesConfig)
```

### `backend/api/datasets.py`

```python
class PillarScores(BaseModel):
    effectiveness: Optional[int] = None  # 1..5
    efficiency:    Optional[int] = None
    robustness:    Optional[int] = None
    safety:        Optional[int] = None
    notes:         str = ""              # ≤ 500 chars

class DatasetEntryCreate(BaseModel):
    ...
    agent_type:    Optional[AgentType] = None  # resolved server-side if null
    pillar_scores: PillarScores = Field(default_factory=PillarScores)
```

### `backend/api/insights.py` (new)

```python
class InsightsRequest(BaseModel):
    message_id: str
    agent_name: Optional[str] = None
    agent_type: Optional[AgentType] = None
    label: Optional[str] = None
    case_type: Optional[str] = None
    user_input: str = ""
    agent_output: Any = None
    tool_trace: list[dict] = []
    expected_response: str = ""
    remarks: str = ""
    judge_overall_rationale: str = ""
    judge_side_effect: Optional[dict] = None
    current_pillar_scores: Optional[PillarScores] = None

class PlaybookSuggestion(BaseModel):
    rationale:  str = ""
    confidence: Literal["high","medium","low"] = "medium"

class PromptSuggestion(BaseModel):
    rationale:      str = ""
    suggested_diff: str = ""
    confidence:     Literal["high","medium","low"] = "medium"
    applicable:     bool = False  # server-enforced

class InsightsResponse(BaseModel):
    message_id: str
    agent_name: Optional[str]
    agent_type: Optional[str]
    playbook_suggestion: PlaybookSuggestion
    prompt_suggestion:   PromptSuggestion
    pillar_scores_draft: PillarScores
```

### Persisted entry document (added fields)

```jsonc
{
  // ... 002/003/004 fields ...
  "agent_type": "multimodal_3d",        // FR-203
  "pillar_scores": {                     // FR-204
    "effectiveness": 4,
    "efficiency":    null,
    "robustness":    2,
    "safety":        5,
    "notes":         "safety dropped due to PII in tool output"
  }
}
```

## YAML config (new block)

```yaml
platform:
  # ...
  agent_types:
    default: text
    mappings:
      - agent_name: act
        type: multimodal_3d
        notes: "SketchUp 3D-generation agent"
      - agent_name: chat
        type: text
```

When the block is absent, every agent resolves to `text`. Existing config files keep working unchanged.

## State machine: `prompt_suggestions.status`

```
            ┌──────────┐
            │ proposed │ ◄── default on insert
            └────┬─────┘
   accept  ┌─────┼─────┐  reject
           ▼     │     ▼
     ┌──────────┐│┌──────────┐
     │ accepted │││ rejected │
     └─────┬────┘│└─────┬────┘
           │     │      │
           ▼     ▼      ▼
                ┌──────────┐
                │ archived │
                └──────────┘
```

- `proposed`: just generated, awaiting reviewer triage.
- `accepted`: reviewer agrees. Export is a manual step (out of scope).
- `rejected`: reviewer disagrees. Kept for audit.
- `archived`: reviewer is done with it. Hidden from default queries.

No state ever transitions back to `proposed`. Reviewers create a new suggestion if they want to try again.
