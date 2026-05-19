# Contract: Sessions

## GET /api/sessions

Proxies to the platform messages API using the configured adapter, applies the schema
map, and returns a normalized paginated response.

**Query parameters**
- `page`: integer, 1-based (default 1)
- `page_size`: integer (default 25, max 100)
- `agent_name`: string, optional
- `user_id`: string, optional
- `date_from`: ISO8601 date, optional
- `date_to`: ISO8601 date, optional
- `q`: free-text, optional

**200 OK**
```json
{
  "messages": [ NormalizedMessage, ... ],
  "pagination": {
    "page": 1,
    "page_size": 25,
    "total_count": 1230,
    "total_pages": 50
  },
  "warnings": [
    { "code": "schema_skip", "message": "2 rows dropped for missing required field 'session_id'" }
  ]
}
```

**502 Bad Gateway** — platform API unreachable or returned invalid shape. Body:
```json
{ "error": "platform_unreachable", "config_field": "platform.base_url", "detail": "..." }
```

## GET /api/sessions/{session_id}

Returns all normalized messages for one session, in timestamp order.

**200 OK**
```json
{ "session_id": "...", "messages": [ NormalizedMessage, ... ] }
```

## GET /api/attachments?url=<encoded>

Proxies a single attachment fetch using platform auth. URL must match
`platform.endpoints.attachments_allowlist`. Responds with streamed bytes and the
upstream content-type. 403 if the URL is not in the allow-list.
