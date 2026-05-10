import type { Charger } from "../api";

interface Props {
  chargers: Charger[];
}

const statusColor: Record<string, string> = {
  Available: "var(--green)",
  Charging: "var(--accent)",
  Faulted: "var(--red)",
  Unavailable: "var(--orange)",
  Preparing: "var(--yellow)",
  Finishing: "var(--yellow)",
};

export function ChargerGrid({ chargers }: Props) {
  return (
    <div style={styles.panel}>
      <h2 style={styles.heading}>
        Charger Fleet
        <span style={styles.count}>{chargers.length}</span>
      </h2>
      {chargers.length === 0 && <p style={styles.empty}>No chargers seen yet.</p>}
      <div style={styles.grid}>
        {chargers.map((cp) => (
          <div key={cp.id} style={styles.card}>
            <div style={styles.cardHeader}>
              <span style={styles.cpId}>{cp.id}</span>
              <span
                style={{
                  ...styles.badge,
                  background: cp.is_online ? "var(--green)" : "var(--red)",
                  color: "#000",
                }}
              >
                {cp.is_online ? "Online" : "Offline"}
              </span>
            </div>
            {cp.vendor && (
              <p style={styles.meta}>
                {cp.vendor} · {cp.model}
              </p>
            )}
            {cp.ip_address && <p style={styles.meta}>{cp.ip_address}</p>}
            {cp.connectors.length > 0 && (
              <div style={styles.connectors}>
                {cp.connectors.map((c) => (
                  <div key={c.connector_id} style={styles.connector}>
                    <span style={styles.connectorId}>C{c.connector_id}</span>
                    <span
                      style={{
                        ...styles.dot,
                        background: statusColor[c.status ?? ""] ?? "var(--text-muted)",
                      }}
                    />
                    <span style={styles.connectorStatus}>{c.status ?? "—"}</span>
                    {c.active_id_tag && (
                      <span style={styles.tag}>{c.active_id_tag}</span>
                    )}
                    {c.error_code && c.error_code !== "NoError" && (
                      <span style={styles.errorCode}>{c.error_code}</span>
                    )}
                  </div>
                ))}
              </div>
            )}
            {cp.last_seen_at && (
              <p style={styles.lastSeen}>
                Last seen {new Date(cp.last_seen_at).toLocaleTimeString()}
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
  grid: { display: "flex", flexDirection: "column", gap: 8 },
  card: {
    background: "var(--surface-2)",
    border: "1px solid var(--border)",
    borderRadius: 8,
    padding: "10px 12px",
    display: "flex",
    flexDirection: "column",
    gap: 4,
  },
  cardHeader: { display: "flex", alignItems: "center", justifyContent: "space-between" },
  cpId: { fontWeight: 600, fontSize: 13, color: "var(--text)" },
  badge: { fontSize: 10, fontWeight: 700, borderRadius: 4, padding: "2px 6px" },
  meta: { color: "var(--text-muted)", fontSize: 11 },
  connectors: { display: "flex", flexDirection: "column", gap: 3, marginTop: 4 },
  connector: { display: "flex", alignItems: "center", gap: 6 },
  connectorId: { color: "var(--text-muted)", fontSize: 11, width: 20 },
  dot: { width: 7, height: 7, borderRadius: "50%", flexShrink: 0 },
  connectorStatus: { fontSize: 11 },
  tag: {
    background: "var(--surface)",
    border: "1px solid var(--border)",
    borderRadius: 3,
    padding: "0 4px",
    fontSize: 10,
    color: "var(--accent)",
    marginLeft: "auto",
  },
  errorCode: {
    background: "rgba(248,113,113,0.12)",
    color: "var(--red)",
    borderRadius: 3,
    padding: "0 4px",
    fontSize: 10,
  },
  lastSeen: { color: "var(--text-muted)", fontSize: 10, marginTop: 2 },
};
