# Contract: Runtime Config

## GET /api/config

Returns the minimal set of config flags the frontend needs for conditional rendering.
Never returns credentials.

**200 OK**
```json
{
  "platform_name": "string",
  "llm_enabled": true,
  "storage_provider": "sqlite",
  "auth_enabled": true
}
```
