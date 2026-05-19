# Contract: Tool Trace

## Config

```yaml
tool_calls:
  path: "botMessage"                                    # dotted path to array
  filter_by: { field: "response_type", equals: "..." } # optional
  name_field: "agent"
  input_field: "message"
  output_field: "message"
  status_field: "status"
  order: chronological                                  # or "explicit"
  order_field: "step_index"                             # required if order=explicit
  started_at_field: "time_stamp"                        # optional
  ended_at_field: null                                  # optional
```

## Output

Each row's `tool_trace` is an array of:

```json
{
  "order": 1,
  "name": "ruby_exec",
  "input": "<string or JSON>",
  "output": "<string or JSON>",
  "status": "success | in_progress | failed",
  "started_at": "ISO8601",
  "ended_at": "ISO8601 | null"
}
```

## Expected-tools config (reviewer-authored, per-entry)

```json
{
  "required": ["ruby_exec"],
  "forbidden": ["delete_scene"],
  "arg_constraints": [
    { "tool": "ruby_exec", "path": "language", "op": "eq", "value": "ruby" },
    { "tool": "autogen",   "path": "args.model", "op": "in", "value": ["claude-sonnet-4-6", "claude-opus-4-7"] }
  ],
  "ordered": false
}
```

`op` ∈ `{eq, ne, in, not_in, contains, startswith, endswith, regex}`.
`path` is a dotted path into the tool's `input` (parsed as JSON if it's a string).
