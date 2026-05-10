import { useEffect, useRef } from "react";
import type { OcppEvent } from "../api";

interface Props {
  events: OcppEvent[];
}

const EVENT_COLORS: Record<string, string> = {
  cp_connected: "var(--green)",
  cp_disconnected: "var(--red)",
  boot_notification: "var(--accent)",
  status_update: "var(--yellow)",
  start_transaction: "var(--green)",
  stop_transaction: "var(--orange)",
  authorize: "var(--accent)",
  meter_values: "var(--text-muted)",
  heartbeat: "var(--border)",
  data_transfer: "var(--text-muted)",
  server_error: "var(--red)",
  encoding_error: "var(--orange)",
};

function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleTimeString();
}

export function EventFeed({ events }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events.length]);

  return (
    <div style={styles.panel}>
      <h2 style={styles.heading}>
        Live Event Feed
        <span style={styles.count}>{events.length}</span>
      </h2>
      <div style={styles.feed}>
        {events.length === 0 && <p style={styles.empty}>Waiting for events…</p>}
        {events.map((ev, i) => (
          <div key={i} style={styles.row}>
            <span style={styles.time}>{fmtTime(ev.occurred_at)}</span>
            <span
              style={{
                ...styles.type,
                color: EVENT_COLORS[ev.event_type] ?? "var(--text-muted)",
              }}
            >
              {ev.event_type}
            </span>
            {ev.cp_id && <span style={styles.cp}>{ev.cp_id}</span>}
            {ev.connector_id != null && (
              <span style={styles.connector}>C{ev.connector_id}</span>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  panel: { display: "flex", flexDirection: "column", gap: 12, minHeight: 0 },
  heading: {
    fontSize: 11,
    fontWeight: 600,
    textTransform: "uppercase",
    letterSpacing: "0.08em",
    color: "var(--text-muted)",
    display: "flex",
    alignItems: "center",
    gap: 8,
    flexShrink: 0,
  },
  count: {
    background: "var(--surface-2)",
    borderRadius: 4,
    padding: "1px 6px",
    fontSize: 11,
    color: "var(--text)",
  },
  feed: {
    flex: 1,
    overflowY: "auto",
    display: "flex",
    flexDirection: "column",
    gap: 2,
    maxHeight: 280,
  },
  empty: { color: "var(--text-muted)", fontSize: 12 },
  row: {
    display: "flex",
    alignItems: "center",
    gap: 8,
    padding: "3px 6px",
    borderRadius: 4,
    background: "var(--surface-2)",
    fontSize: 11,
    fontFamily: "'JetBrains Mono', 'Fira Mono', monospace",
  },
  time: { color: "var(--text-muted)", minWidth: 72 },
  type: { fontWeight: 600, minWidth: 140 },
  cp: { color: "var(--text)" },
  connector: { color: "var(--text-muted)" },
};
