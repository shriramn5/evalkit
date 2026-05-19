# Contract: Datasets

All routes require basic auth. Replaces 001's `/api/eval-sets` (the old route
remains as a redirect to `/api/datasets` for one release).

## POST /api/datasets/entries

Create a single DatasetEntry. Body is the full `DatasetEntry` JSON (without `id`,
`reviewer_id`, `created_at`, `updated_at` which are server-assigned). Returns the
saved document.

## PATCH /api/datasets/entries/{id}

Partial update. Immutable: `id`, `schema_version`, `reviewer_id`, `created_at`,
`captured.*` (the captured snapshot is by definition immutable). Mutable:
`reviewer.*`, `dataset_names`, `label`.

## DELETE /api/datasets/entries/{id}

Soft-delete (sets `deleted_at`). A follow-up PATCH clearing `deleted_at` restores.

## GET /api/datasets

List distinct dataset names with counts.

```json
{
  "datasets": [
    { "name": "regression-may-2026", "entry_count": 42, "updated_at": "..." }
  ]
}
```

## GET /api/datasets/{name}/entries?...

List entries in a named dataset with filters (`agent_name`, `label`, `date_from`,
`date_to`, `page`, `page_size`).

## GET /api/datasets/{name}/export?format=json

Stream the dataset as a JSON array of full `DatasetEntry` documents.

CSV export is intentionally NOT offered in 002 — Trimble Studio's Test Set
import format will drive the flat-tabular export once documented.
