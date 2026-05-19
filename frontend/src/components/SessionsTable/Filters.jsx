import { useState, useEffect } from "react";
import { FilterWidget } from "./columnFilters.jsx";

export default function Filters({ columns, value, onChange }) {
  const [local, setLocal] = useState(value);
  useEffect(() => setLocal(value), [value]);

  const set = (k, v) => setLocal((l) => ({ ...l, [k]: v }));
  const apply = (e) => {
    e.preventDefault();
    const payload = { ...local };
    (columns || []).forEach((c) => {
      if (c.filter === "daterange" && Array.isArray(payload[c.id])) {
        const [from, to] = payload[c.id];
        if (from) payload.date_from = from;
        if (to) payload.date_to = to;
        delete payload[c.id];
      }
    });
    onChange(payload);
  };

  return (
    <form className="filters" onSubmit={apply}>
      {(columns || [])
        .filter((c) => c.filter && c.filter !== "none")
        .map((c) => (
          <FilterWidget
            key={c.id}
            column={c}
            value={local[c.id]}
            onChange={(v) => set(c.id, v)}
          />
        ))}
      <input
        placeholder="Search (user input / response)"
        value={local.q || ""}
        onChange={(e) => set("q", e.target.value)}
      />
      <button className="btn primary">Apply</button>
      <button
        type="button"
        className="btn secondary"
        onClick={() => {
          setLocal({});
          onChange({});
        }}
      >
        Clear
      </button>
    </form>
  );
}
