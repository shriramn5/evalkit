# Contract: /api/eval-playbook/*

**Spec**: [../spec.md](../spec.md)

## GET /api/eval-playbook/entries

```http
GET /api/eval-playbook/entries
  ?agent_name=act                  # required
  &include_archived=false          # default false
  &limit=100                       # default 100, max 500

200 OK
{
  "agent_name": "act",
  "entries": [
    {
      "id": "uuid",
      "agent_name": "act",
      "rationale": "...",
      "source_eval_entry_id": "uuid|null",
      "confidence": "high|medium|low",
      "model_version_observed": "claude-opus-4-7",
      "created_by": "reviewer",
      "created_at": "iso8601",
      "updated_at": "iso8601",
      "archived_at": "iso8601|null"
    }
  ],
  "total_count": 17
}
```

## POST /api/eval-playbook/entries

Direct creation (the eval-save flow uses this implicitly via `playbook_capture: true` on dataset POST).

```http
POST /api/eval-playbook/entries
{
  "agent_name": "act",                 // required
  "rationale": "...",                  // required, 1..2000 chars
  "source_eval_entry_id": "uuid|null",
  "confidence": "high|medium|low",     // default 'medium'
  "model_version_observed": "..."      // optional
}

201 Created → returns the inserted entry
422 if rationale empty or > 2000 chars
```

## PATCH /api/eval-playbook/entries/{id}

```http
PATCH /api/eval-playbook/entries/{id}
{
  "rationale": "...",
  "confidence": "low"
}

200 OK → updated entry
404 if not found
422 if attempting to change agent_name (immutable)
```

## DELETE /api/eval-playbook/entries/{id}

Soft delete via `archived_at`.

```http
DELETE /api/eval-playbook/entries/{id}
204 No Content
```

## GET /api/eval-playbook/preview

For debugging the prompt-injection logic.

```http
GET /api/eval-playbook/preview?agent_name=act

200 OK
{
  "agent_name": "act",
  "section_text": "## Past reviewer wisdom for this agent\n\n- (high) ...\n- (medium) ...",
  "tokens_used": 487,
  "tokens_budget": 1500,
  "entries_included": 5,
  "entries_skipped": 12
}
```

## POST /api/datasets/entries / /api/eval-sets/entries — extension

Adds two optional fields (003 already covers the route aliasing):

```json
{
  // ...existing fields...
  "playbook_capture": true,            // NEW. Default false. Ignored if agent_name is null.
  "playbook_confidence": "high"        // NEW. Default 'high' if label='bad', else 'medium'.
}
```

When `playbook_capture: true`, the server creates a `playbook_entries` row in the same transaction. The eval-set entry response gains:

```json
{
  // ...existing eval entry...
  "playbook_entry_id": "uuid|null"     // NEW. Non-null iff a playbook entry was created.
}
```
