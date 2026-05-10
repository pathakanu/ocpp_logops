import type { ActiveTransaction } from "../api";

interface Props {
  transactions: ActiveTransaction[];
}

function fmtDuration(minutes: number | null): string {
  if (minutes == null) return "—";
  if (minutes < 60) return `${minutes.toFixed(0)} min`;
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return `${h}h ${m}m`;
}

export function TransactionList({ transactions }: Props) {
  return (
    <div style={styles.panel}>
      <h2 style={styles.heading}>
        Active Sessions
        <span style={styles.count}>{transactions.length}</span>
      </h2>
      {transactions.length === 0 && (
        <p style={styles.empty}>No active charging sessions.</p>
      )}
      <div style={styles.list}>
        {transactions.map((tx) => (
          <div key={tx.tx_key} style={styles.row}>
            <div style={styles.rowMain}>
              <span style={styles.dot} />
              <span style={styles.cp}>{tx.charger_id}</span>
              <span style={styles.connector}>C{tx.connector_id}</span>
              {tx.id_tag && <span style={styles.tag}>{tx.id_tag}</span>}
              <span style={styles.duration}>{fmtDuration(tx.duration_minutes)}</span>
            </div>
            {tx.started_at && (
              <p style={styles.startTime}>
                Started {new Date(tx.started_at).toLocaleTimeString()}
              </p>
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
  empty: { color: "var(--text-muted)", fontSize: 12 },
  list: { display: "flex", flexDirection: "column", gap: 6 },
  row: {
    background: "var(--surface-2)",
    border: "1px solid var(--border)",
    borderRadius: 6,
    padding: "8px 10px",
    display: "flex",
    flexDirection: "column",
    gap: 3,
  },
  rowMain: { display: "flex", alignItems: "center", gap: 8 },
  dot: {
    width: 8,
    height: 8,
    borderRadius: "50%",
    background: "var(--green)",
    boxShadow: "0 0 6px var(--green)",
    flexShrink: 0,
  },
  cp: { fontWeight: 600, fontSize: 12 },
  connector: { color: "var(--text-muted)", fontSize: 11 },
  tag: {
    background: "var(--surface)",
    border: "1px solid var(--border)",
    borderRadius: 3,
    padding: "0 5px",
    fontSize: 10,
    color: "var(--accent)",
  },
  duration: {
    marginLeft: "auto",
    fontWeight: 600,
    fontSize: 12,
    color: "var(--green)",
    fontVariantNumeric: "tabular-nums",
  },
  startTime: { color: "var(--text-muted)", fontSize: 10 },
};
