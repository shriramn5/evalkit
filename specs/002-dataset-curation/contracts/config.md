# Contract: Runtime Config (002)

## GET /api/config

Updated response shape:

```json
{
  "platform_name": "string",
  "llm_enabled": true,
  "storage_provider": "sqlite",
  "auth_enabled": true,
  "columns": [
    { "id": "agent_name", "label": "Agent", "type": "string", "filter": "equality" }
  ],
  "checks": [
    { "id": "no_errors", "type": "error_present", "cost": "free", "applies_to": null }
  ],
  "tool_trace_enabled": true
}
```

`columns` is the declared list (minus the `path`, which is not needed by the UI).
`checks` gives the UI enough to render the status strip even before results arrive.
Credentials are never returned.
