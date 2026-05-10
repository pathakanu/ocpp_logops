const BASE = "/api/v1";

export interface Charger {
  id: string;
  vendor: string | null;
  model: string | null;
  ip_address: string | null;
  is_online: boolean;
  last_seen_at: string | null;
  connectors: Connector[];
}

export interface Connector {
  connector_id: number;
  status: string | null;
  error_code: string | null;
  active_id_tag: string | null;
}

export interface Anomaly {
  id: string;
  charger_id: string;
  failure_code: string;
  severity: string;
  confidence: number;
  hypothesis: string;
  recommended_action: string;
  status: string;
  created_at: string | null;
}

export interface ActiveTransaction {
  tx_key: string;
  charger_id: string;
  connector_id: number;
  id_tag: string | null;
  started_at: string | null;
  duration_minutes: number | null;
}

export interface OcppEvent {
  cp_id: string | null;
  event_type: string;
  connector_id: number | null;
  payload: Record<string, unknown>;
  occurred_at: string | null;
}

export async function fetchChargers(): Promise<Charger[]> {
  const r = await fetch(`${BASE}/chargers`);
  return r.json();
}

export async function fetchAnomalies(): Promise<Anomaly[]> {
  const r = await fetch(`${BASE}/anomalies?limit=50`);
  return r.json();
}

export async function fetchActiveTransactions(): Promise<ActiveTransaction[]> {
  const r = await fetch(`${BASE}/transactions/active`);
  return r.json();
}
