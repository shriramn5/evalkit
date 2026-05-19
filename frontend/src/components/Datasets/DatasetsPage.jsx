import { useEffect, useState } from "react";
import { api } from "../../api/client.js";

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(null);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const resp = await api.listDatasets();
        setDatasets(resp.datasets || []);
      } catch (ex) {
        setErr(ex.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <section className="eval-sets-page">
      <h2>Datasets</h2>
      <p className="hint">
        Datasets are curated locally in SQLite. Add entries from any session row and export them
        as JSON for upload to Trimble Agent Studio.
      </p>
      {loading && <p>Loading…</p>}
      {err && <div className="banner err">{err}</div>}
      {!loading && datasets.length === 0 && !err && (
        <p className="hint">No datasets yet. Open a session, fill an expected response, type a
          dataset name in the comma-separated field, and click <strong>Add to dataset</strong>.</p>
      )}
      {!loading && datasets.length > 0 && (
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
            {datasets.map((d) => (
              <tr key={d.name}>
                <td>{d.name}</td>
                <td>{d.entry_count}</td>
                <td>{d.updated_at}</td>
                <td>
                  <a className="btn secondary" href={api.datasetExportUrl(d.name)} download>
                    Export JSON
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
