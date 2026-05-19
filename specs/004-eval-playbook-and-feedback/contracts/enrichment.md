# Contract: enrichment + feedback_mapping (YAML)

**Spec**: [../spec.md](../spec.md) · **Plan**: [../plan.md](../plan.md)

## YAML shape

```yaml
platform:
  # ...existing fields...

  # Per-row secondary API joins. Optional. May be empty list.
  enrichment:
    - name: feedback                                # joined into row.declared.feedback
      endpoint: "/api/v1/feedback/{message_id}"     # absolute or relative to platform.base_url
      auth: inherit                                 # 'inherit' = reuse platform.auth; 'none' = unauthenticated
      join_on: message_id                           # raw_message field substituted into {message_id}
      fields:
        user_rating:  "rating"                      # output_name → JSONPath in response body
        user_comment: "comment"
        thumbs:       "thumb_state"
      on_failure: warn                              # warn (default) | skip | hard_fail
      cache_ttl: 3600                               # seconds; 0 disables cache

  # Tells EvalKit which fields encode user feedback. Optional.
  # If absent, all feedback-driven UI is silently disabled.
  feedback_mapping:
    rating_field:   "feedback.user_rating"          # path in row.declared (post-enrichment merge)
    rating_scale:
      min: 1
      max: 5
      positive_threshold: 4
      negative_threshold: 2
    comment_field:  "feedback.user_comment"
    thumbs_field:   "feedback.thumbs"
```

## Behavior

### Enrichment fetch

For each row in a fetched page, the backend issues parallel async requests to each enrichment endpoint, bounded to 8 concurrent requests per page. Results merge into `row.declared.<join.name>` (e.g. `row.declared.feedback.user_rating`).

### `on_failure` policies

| Value | Behavior |
|---|---|
| `warn` (default) | Row is returned with `null` for the missing enrichment fields. A one-time banner surfaces in the UI listing failed enrichment names. Logs a `WARN`. |
| `skip` | The row is dropped from the response entirely. Useful when the enrichment is essential. |
| `hard_fail` | Sessions endpoint returns `502 platform_unreachable` with `config_field: platform.enrichment.<name>`. |

### Caching

`cache_ttl > 0`: in-process LRU keyed by `(join.name, message_id)`. TTL in seconds. Capped at 10,000 entries per join (LRU evicts oldest).

`cache_ttl == 0`: no caching. Every page render re-fetches.

### Feedback feature flag

`feedback_mapping` is **the** signal for "feedback features are enabled." When absent:

- `negative_feedback_present` and `positive_feedback_present` checks are unregistered.
- `GET /api/config` returns `feedback_enabled: false`.
- Frontend skips auto-judge on 👎 and pre-fill on 👍.
- Sessions table does not render the feedback column.
- Sessions API returns rows with `feedback: null` regardless of any enrichment results.

This is the cheap path that lets us ship 004 against today's SketchUp config without any feature toggles in code.

## Errors / validation

- `feedback_mapping.rating_scale` is required iff `rating_field` is set.
- `feedback_mapping` requires at least `rating_field` OR `thumbs_field` (validator on the Pydantic model).
- An enrichment endpoint that returns 5xx with `on_failure=hard_fail` raises during `GET /api/sessions` and surfaces config field name in the 502 detail.
