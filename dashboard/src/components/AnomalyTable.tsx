import type { Anomaly } from "../api";

interface Props {
  anomalies: Anomaly[];
}

const SEV_STYLE: Record<string, React.CSSProperties> = {
  P0: { background: "rgba(248,113,113,0.15)", color: "var(--p0)", border: "1px solid rgba(248,113,113,0.3)" },
  P1: { background: "rgba(251,191,36,0.12)", color: "var(--p1)", border: "1px solid rgba(251,191,36,0.3)" },
  P2: { background: "rgba(96,165,250,0.1)", color: "var(--p2)", border: "1px solid rgba(96,165,250,0.3)" },
};

export function AnomalyTable({ anomalies }: Props) {
  return (
    <div style={styles.panel}>
      <h2 style={styles.heading}>
        Active Anomalies
        <span style={styles.count}>{anomalies.length}</span>
        <span style={styles.shadowBadge}>shadow mode</span>
      </h2>
      {anomalies.length === 0 && (
        <p style={styles.empty}>No anomalies detected. ✓</p>
      )}
      <div style={styles.list}>
        {anomalies.map((a) => (
          <div key={a.id} style={styles.row}>
            <div style={styles.rowTop}>
              <span style={{ ...styles.sev, ...SEV_STYLE[a.severity] }}>
                {a.severity}
              </span>
              <span style={styles.code}>{a.failure_code}</span>
              <span style={styles.cp}>{a.charger_id}</span>
              <span style={styles.conf}>{(a.confidence * 100).toFixed(0)}%</span>
              {a.created_at && (
                <span style={styles.time}>
                  {new Date(a.created_at).toLocaleTimeString()}
                </span>
              )}
            </div>
            {a.hypothesis && <p style={styles.hypothesis}>{a.hypothesis}</p>}
            {a.recommended_action && (
              <p style={styles.action}>→ {a.recommended_action}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  panel: { display: "flex", flexDirection: "column", gap: 12 },
  heading: {
    fontSize: 11,
    fontWeight: 600,
    textTransform: "uppercase",
    letterSpacing: "0.08em",
    color: "var(--text-muted)",
    display: "flex",
    alignItems: "center",
    gap: 8,
  },
  count: {
    background: "var(--surface-2)",
    borderRadius: 4,
    padding: "1px 6px",
    fontSize: 11,
    color: "var(--text)",
  },
  shadowBadge: {
    fontSize: 9,
    fontWeight: 600,
    letterSpacing: "0.05em",
    background: "rgba(79,142,247,0.12)",
    color: "var(--accent)",
    border: "1px solid rgba(79,142,247,0.3)",
    borderRadius: 4,
    padding: "1px 5px",
  },
  empty: { color: "var(--green)", fontSize: 12 },
  list: { display: "flex", flexDirection: "column", gap: 6, maxHeight: 300, overflowY: "auto" },
  row: {
    background: "var(--surface-2)",
    border: "1px solid var(--border)",
    borderRadius: 6,
    padding: "8px 10px",
    display: "flex",
    flexDirection: "column",
    gap: 4,
  },
  rowTop: { display: "flex", alignItems: "center", gap: 8 },
  sev: { fontSize: 10, fontWeight: 700, borderRadius: 4, padding: "2px 5px" },
  code: { fontWeight: 700, fontSize: 12, color: "var(--text)" },
  cp: { color: "var(--text-muted)", fontSize: 11 },
  conf: { marginLeft: "auto", color: "var(--text-muted)", fontSize: 11 },
  time: { color: "var(--text-muted)", fontSize: 10 },
  hypothesis: { color: "var(--text)", fontSize: 11, lineHeight: 1.4 },
  action: { color: "var(--accent)", fontSize: 11, fontStyle: "italic" },
};
