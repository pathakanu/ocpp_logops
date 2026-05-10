import { useCallback, useEffect, useState } from "react";
import type { Anomaly, ActiveTransaction, Charger, OcppEvent } from "./api";
import { fetchAnomalies, fetchActiveTransactions, fetchChargers } from "./api";
import { AnomalyTable } from "./components/AnomalyTable";
import { ChargerGrid } from "./components/ChargerGrid";
import { EventFeed } from "./components/EventFeed";
import { TransactionList } from "./components/TransactionList";
import type { WsMessage } from "./hooks/useWebSocket";
import { useWebSocket } from "./hooks/useWebSocket";

const WS_URL =
  typeof window !== "undefined"
    ? `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws`
    : "ws://localhost:8000/ws";

const MAX_EVENTS = 200;

export default function App() {
  const [chargers, setChargers] = useState<Charger[]>([]);
  const [events, setEvents] = useState<OcppEvent[]>([]);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [transactions, setTransactions] = useState<ActiveTransaction[]>([]);
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

  // Periodic REST refresh for chargers + transactions (not event-driven)
  const refresh = useCallback(async () => {
    const [c, a, t] = await Promise.all([
      fetchChargers(),
      fetchAnomalies(),
      fetchActiveTransactions(),
    ]);
    setChargers(c);
    setAnomalies(a);
    setTransactions(t);
    setLastRefresh(new Date());
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 10_000);
    return () => clearInterval(id);
  }, [refresh]);

  const handleWsMessage = useCallback((msg: WsMessage) => {
    if (msg.type === "event_ingested") {
      const ev = msg.data as unknown as OcppEvent;
      setEvents((prev) => [...prev.slice(-(MAX_EVENTS - 1)), ev]);
    } else if (msg.type === "charger_update") {
      const { cp_id, is_online } = msg.data as { cp_id: string; is_online: boolean };
      setChargers((prev) =>
        prev.map((c) => (c.id === cp_id ? { ...c, is_online } : c))
      );
    } else if (msg.type === "anomaly_shadow") {
      const a = msg.data as unknown as Anomaly;
      setAnomalies((prev) => [{ ...a, id: crypto.randomUUID(), created_at: new Date().toISOString() }, ...prev.slice(0, 49)]);
    }
  }, []);

  const connected = useWebSocket(WS_URL, handleWsMessage);

  return (
    <div style={layout.root}>
      {/* Header */}
      <header style={layout.header}>
        <div style={layout.headerLeft}>
          <span style={layout.logo}>⚡ Urjza Ops Intelligence</span>
          {lastRefresh && (
            <span style={layout.lastRefresh}>
              refreshed {lastRefresh.toLocaleTimeString()}
            </span>
          )}
        </div>
        <div style={layout.wsIndicator}>
          <span
            style={{
              ...layout.wsDot,
              background: connected ? "var(--green)" : "var(--red)",
              boxShadow: connected ? "0 0 6px var(--green)" : "none",
            }}
          />
          <span style={layout.wsLabel}>{connected ? "Live" : "Reconnecting…"}</span>
        </div>
      </header>

      {/* 2×2 Grid */}
      <main style={layout.grid}>
        <div style={layout.cell}>
          <ChargerGrid chargers={chargers} />
        </div>
        <div style={layout.cell}>
          <AnomalyTable anomalies={anomalies} />
        </div>
        <div style={layout.cell}>
          <EventFeed events={events} />
        </div>
        <div style={layout.cell}>
          <TransactionList transactions={transactions} />
        </div>
      </main>
    </div>
  );
}

const layout: Record<string, React.CSSProperties> = {
  root: {
    display: "flex",
    flexDirection: "column",
    height: "100vh",
    overflow: "hidden",
    background: "var(--bg)",
  },
  header: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    padding: "10px 20px",
    borderBottom: "1px solid var(--border)",
    background: "var(--surface)",
    flexShrink: 0,
  },
  headerLeft: { display: "flex", alignItems: "center", gap: 16 },
  logo: { fontWeight: 700, fontSize: 14, color: "var(--text)", letterSpacing: "-0.01em" },
  lastRefresh: { color: "var(--text-muted)", fontSize: 11 },
  wsIndicator: { display: "flex", alignItems: "center", gap: 6 },
  wsDot: { width: 8, height: 8, borderRadius: "50%", transition: "all 0.3s" },
  wsLabel: { fontSize: 11, color: "var(--text-muted)", fontWeight: 500 },
  grid: {
    flex: 1,
    display: "grid",
    gridTemplateColumns: "1fr 1fr",
    gridTemplateRows: "1fr 1fr",
    gap: 1,
    background: "var(--border)",
    overflow: "hidden",
  },
  cell: {
    background: "var(--surface)",
    padding: 16,
    overflow: "auto",
  },
};
