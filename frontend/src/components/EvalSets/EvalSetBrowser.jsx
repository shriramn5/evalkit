export default function EvalSetBrowser({ sets, onOpen }) {
  if (sets.length === 0) return <p className="hint">No eval sets yet. Save eval entries and assign them to a set.</p>;
  return (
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
          <tr key={s.name}>
            <td>{s.name}</td>
            <td>{s.entry_count}</td>
            <td>{s.updated_at}</td>
            <td>
              <button className="btn secondary" onClick={() => onOpen(s.name)}>
                Export…
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
