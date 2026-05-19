/**
 * EvalSetSelector — multi-select dropdown for eval set names with inline create.
 *
 * Props:
 *   value: string[]                       // selected set names
 *   onChange: (newSelected: string[]) => void
 *   defaultName?: string                  // optional: localStorage-backed last-used set
 */

import { useEffect, useState } from "react";
import { api } from "../../api/client.js";

export default function EvalSetSelector({ value, onChange, defaultName }) {
  const [available, setAvailable] = useState([]);
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState(""); // text in the "create new" input

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const resp = await api.listEvalSets();
        if (!cancelled) {
          setAvailable((resp.eval_sets || resp.datasets || []).map((s) => s.name));
        }
      } catch (e) {
        // silently ignore — user can still type a new name
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const toggle = (name) => {
    const set = new Set(value || []);
    if (set.has(name)) set.delete(name);
    else set.add(name);
    onChange(Array.from(set));
  };

  const createNew = () => {
    const name = draft.trim();
    if (!name) return;
    if ((value || []).includes(name)) {
      setDraft("");
      return;
    }
    onChange([...(value || []), name]);
    if (!available.includes(name)) {
      setAvailable([...available, name]);
    }
    setDraft("");
  };

  const onKeyDown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      createNew();
    }
  };

  // Default into the most recent set if value is empty.
  useEffect(() => {
    if ((value || []).length === 0 && defaultName && available.includes(defaultName)) {
      onChange([defaultName]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [defaultName, available]);

  return (
    <div style={{ border: "1px solid #ccc", borderRadius: 4, padding: 6 }}>
      {loading ? (
        <span className="hint">Loading eval sets…</span>
      ) : (
        <>
          {available.length > 0 ? (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 6 }}>
              {available.map((n) => {
                const selected = (value || []).includes(n);
                return (
                  <button
                    key={n}
                    type="button"
                    onClick={() => toggle(n)}
                    style={{
                      padding: "2px 8px",
                      fontSize: 12,
                      borderRadius: 12,
                      border: "1px solid #ccc",
                      background: selected ? "#0063A3" : "#f5f5f5",
                      color: selected ? "white" : "#333",
                      cursor: "pointer",
                    }}
                  >
                    {selected ? "✓ " : ""}
                    {n}
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="hint" style={{ fontSize: 12, marginBottom: 6 }}>
              No eval sets yet — type a name below to create one.
            </div>
          )}
          <div style={{ display: "flex", gap: 4 }}>
            <input
              type="text"
              placeholder="+ Create eval set…"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              style={{ flex: 1, fontSize: 12 }}
            />
            <button
              type="button"
              className="btn secondary"
              onClick={createNew}
              disabled={!draft.trim()}
              style={{ fontSize: 12, padding: "2px 8px" }}
            >
              + Create
            </button>
          </div>
        </>
      )}
    </div>
  );
}
