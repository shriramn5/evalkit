# Contract: Declared Columns

Columns are declared in `platform.columns: []`. Each entry:

```yaml
- id: unique-slug             # used as column key in API response
  label: "Human readable"     # shown in table header
  path: "dotted.path.in.raw"  # extracted via the same dotted-path rules as schema_map
  type: string | enum | number | datetime | json | boolean
  filter: substring | equality | range | daterange | none
```

`type` drives rendering (string shown as text, datetime shown as localized, json
rendered as pretty-printed preview). `filter` drives the filter widget in the table
header. `filter: none` disables the column's filter UI but the column is still shown.

The extractor returns the raw value at `path`. Missing paths render as `—` and
emit a one-time config warning banner listing the offending ids.
