import { api } from "../../api/client.js";

export default function ExportDialog({ setName, onClose }) {
  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.3)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 20,
      }}
      onClick={onClose}
    >
      <div
        style={{
          background: "white",
          padding: 20,
          borderRadius: 6,
          minWidth: 320,
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <h3>Export «{setName}»</h3>
        <p className="hint">
          JSON gives full structured EvalEntry documents. CSV is DPO-friendly
          (prompt / chosen / rejected).
        </p>
        <div style={{ display: "flex", gap: 8 }}>
          <a className="btn primary" href={api.exportUrl(setName, "json")} download>
            Download JSON
          </a>
          <a className="btn secondary" href={api.exportUrl(setName, "csv")} download>
            Download CSV
          </a>
          <button className="btn secondary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
