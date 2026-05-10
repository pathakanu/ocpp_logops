import { useEffect, useRef, useState } from "react";

export type WsMessage = {
  type: "event_ingested" | "charger_update" | "anomaly_shadow";
  data: Record<string, unknown>;
};

type Handler = (msg: WsMessage) => void;

export function useWebSocket(url: string, onMessage: Handler) {
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const handlerRef = useRef<Handler>(onMessage);
  handlerRef.current = onMessage;

  useEffect(() => {
    let ws: WebSocket;
    let reconnectTimer: ReturnType<typeof setTimeout>;

    function connect() {
      ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        reconnectTimer = setTimeout(connect, 3000);
      };
      ws.onerror = () => ws.close();
      ws.onmessage = (e) => {
        try {
          handlerRef.current(JSON.parse(e.data) as WsMessage);
        } catch {
          // ignore malformed frames
        }
      };
    }

    connect();
    return () => {
      clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [url]);

  return connected;
}
