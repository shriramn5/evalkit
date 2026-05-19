export function renderCell(column, value) {
  if (value == null || value === "") return <span className="hint">—</span>;
  if (column.type === "datetime") return <span>{String(value)}</span>;
  if (column.type === "json") {
    return <span className="hint" title={JSON.stringify(value)}>{JSON.stringify(value).slice(0, 40)}</span>;
  }
  if (column.type === "boolean") return <span>{value ? "✓" : "✗"}</span>;
  return <span>{String(value)}</span>;
}

export function FilterWidget({ column, value, onChange }) {
  if (column.filter === "none") return null;

  if (column.filter === "daterange") {
    const [from, to] = value || ["", ""];
    return (
      <span style={{ display: "inline-flex", gap: 4 }}>
        <input
          type="date"
          value={from}
          onChange={(e) => onChange([e.target.value, to])}
          title={`${column.label} from`}
        />
        <input
          type="date"
          value={to}
          onChange={(e) => onChange([from, e.target.value])}
          title={`${column.label} to`}
        />
      </span>
    );
  }
  if (column.filter === "range" || column.type === "number") {
    return (
      <input
        type="number"
        placeholder={column.label}
        value={value || ""}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }
  // equality + substring use the same widget; the backend differentiates semantics.
  return (
    <input
      type="text"
      placeholder={column.label}
      value={value || ""}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}
