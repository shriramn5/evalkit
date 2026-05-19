import { useEffect, useMemo, useState } from "react";
import { api } from "../../api/client.js";
import { getRuntimeConfig } from "../../config.js";
import Filters from "./Filters.jsx";
import Pagination from "./Pagination.jsx";
import { renderCell } from "./columnFilters.jsx";
import CheckStatusStrip, { rowHasFailure } from "./CheckStatusStrip.jsx";

function TruncatedCell({ value, max = 80 }) {
  const s = value == null ? "" : typeof value === "string" ? value : JSON.stringify(value);
  if (s.length <= max) return <span>{s}</span>;
  return (
    <span title={s} style={{ cursor: "help" }}>
      {s.slice(0, max)}…
    </span>
  );
}

export default function SessionsTable({ onOpenSession }) {
  const runtimeCfg = getRuntimeConfig();
  const declaredColumns = useMemo(() => runtimeCfg?.columns || [], [runtimeCfg]);
  const declaredChecks = useMemo(() => runtimeCfg?.checks || [], [runtimeCfg]);
  const feedbackEnabled = !!runtimeCfg?.feedback_enabled;

  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [failingOnly, setFailingOnly] = useState(false);
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 25,
    total_count: 0,
    total_pages: 1,
  });
  const [filters, setFilters] = useState({});

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setErr(null);
      try {
        const resp = await api.listSessions({
          page: pagination.page,
          page_size: pagination.page_size,
          ...filters,
        });
        if (cancelled) return;
        setRows(resp.messages || []);
        setWarnings(resp.warnings || []);
        setPagination((p) => ({ ...p, ...resp.pagination }));
      } catch (ex) {
        if (!cancelled) setErr(ex.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [pagination.page, pagination.page_size, filters]);

  const colCount =
    declaredColumns.length +
    2 +
    (declaredChecks.length > 0 ? 1 : 0) +
    (feedbackEnabled ? 1 : 0);
  const visibleRows = failingOnly ? rows.filter(rowHasFailure) : rows;

  return (
    <section>
      <Filters
        columns={declaredColumns}
        value={filters}
        onChange={(f) => {
          setFilters(f);
          setPagination((p) => ({ ...p, page: 1 }));
        }}
      />
      {warnings.length > 0 && (
        <div className="banner warn">
          {warnings.map((w, i) => (
            <div key={i}>{w.message}</div>
          ))}
        </div>
      )}
      {err && <div className="banner err">Error: {err}</div>}
      {declaredChecks.length > 0 && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            marginBottom: 8,
            fontSize: 13,
          }}
        >
          <label
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              cursor: "pointer",
            }}
          >
            <input
              type="checkbox"
              checked={failingOnly}
              onChange={(e) => setFailingOnly(e.target.checked)}
            />
            Failing only
          </label>
          <span className="hint">
            {declaredChecks.length} check{declaredChecks.length === 1 ? "" : "s"} configured
          </span>
        </div>
      )}
      <div className="sessions-table">
        <table>
          <thead>
            <tr>
              {declaredChecks.length > 0 && <th>Checks</th>}
              {feedbackEnabled && <th title="User feedback">FB</th>}
              {declaredColumns.map((c) => (
                <th key={c.id}>{c.label}</th>
              ))}
              <th>User input</th>
              <th>Message ID</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={colCount}>Loading…</td>
              </tr>
            )}
            {!loading && visibleRows.length === 0 && (
              <tr>
                <td colSpan={colCount} className="hint">
                  {failingOnly
                    ? "All visible rows pass their checks."
                    : "No messages match your filters."}
                </td>
              </tr>
            )}
            {!loading &&
              visibleRows.map((m) => (
                <tr
                  key={m.message_id}
                  onClick={() => onOpenSession(m.session_id || m.message_id)}
                >
                  {declaredChecks.length > 0 && (
                    <td>
                      <CheckStatusStrip
                        results={m.check_results}
                        declaredChecks={declaredChecks}
                      />
                    </td>
                  )}
                  {feedbackEnabled && (
                    <td
                      title={m.feedback?.comment || ""}
                      style={{
                        textAlign: "center",
                        fontSize: 16,
                        color: m.feedback?.is_negative
                          ? "#c5221f"
                          : m.feedback?.is_positive
                          ? "#188038"
                          : "#bbb",
                      }}
                    >
                      {m.feedback?.is_negative
                        ? "👎"
                        : m.feedback?.is_positive
                        ? "👍"
                        : "—"}
                    </td>
                  )}
                  {declaredColumns.map((c) => (
                    <td key={c.id}>{renderCell(c, m.declared?.[c.id])}</td>
                  ))}
                  <td style={{ maxWidth: 360 }}>
                    <TruncatedCell value={m.user_input} max={80} />
                  </td>
                  <td className="hint">
                    <TruncatedCell value={m.message_id} max={18} />
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
        <Pagination
          pagination={pagination}
          onChange={(page) => setPagination((p) => ({ ...p, page }))}
        />
      </div>
    </section>
  );
}
