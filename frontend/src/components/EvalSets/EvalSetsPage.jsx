import { useEffect, useState } from "react";
import { api } from "../../api/client.js";
import ExportDialog from "./ExportDialog.jsx";

/**
 * EvalSetsPage — landing page that lists every eval set with its entry count.
 *
 * Props:
 *   onOpen?: (name) => void   // when set, clicking a row navigates to detail page (Phase C);
 *                             // when absent, falls back to the Export dialog.
 */
export default function EvalSetsPage({ onOpen }) {
  const [sets, setSets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(null);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const resp = await api.listEvalSets();
        // Backend may return either `eval_sets` (new) or `datasets` (legacy).
        setSets(resp.eval_sets || resp.datasets || []);
      } catch (ex) {
        setErr(ex.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const open = (name) => {
    if (onOpen) onOpen(name);
    else setSelected(name);
  };

  return (
    <section className="eval-sets-page">
      <h2>Eval Sets</h2>
      <p className="hint">
        Curated locally in SQLite. Add entries from any session, then export as JSON for
        upload to Trimble Agent Studio (or any evaluation runner).
      </p>
      {loading && <p>Loading…</p>}
      {err && <div className="banner err">{err}</div>}
      {!loading && sets.length === 0 && !err && (
        <p className="hint">
          No eval sets yet. Open a session, fill an expected response, choose or create an
          eval set in the dropdown, and click <strong>Add to eval set</strong>.
        </p>
      )}
      {!loading && sets.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Entries</th>
              <th>Last updated</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {sets.map((s) => (
              <tr key={s.name} style={{ cursor: "pointer" }} onClick={() => open(s.name)}>
                <td>{s.name}</td>
                <td>{s.entry_count}</td>
                <td>{s.updated_at}</td>
                <td onClick={(e) => e.stopPropagation()}>
                  <a className="btn secondary" href={api.datasetExportUrl(s.name)} download>
                    Export JSON
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {selected && <ExportDialog setName={selected} onClose={() => setSelected(null)} />}
    </section>
  );
}
