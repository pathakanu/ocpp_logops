# Urjza OCPP Ops Intelligence Platform

EV fleet intelligence for Charge Point Operators — built entirely on CSMS log output.
Zero changes required to any Central System.

---

## How it works

```
./cs 2>&1 | python -m collector.main          # pipe CSMS stdout
         ↓
  collector parses every log line → ParsedEvent
         ↓
  FastAPI backend persists to PostgreSQL
         ↓
  LangGraph classifier detects anomalies (F01–F12, shadow mode)
         ↓
  WebSocket push → live React dashboard
         ↓
  Slack alerts, daily digest (M3/M5 — not yet built)
```

The only integration ask to any CPO: "Pipe your CSMS stdout to our collector."

---

## Project structure

```
ocpp_logops/
├── collector/            # Python — log ingestion (stdin / file / HTTP / S3)
│   ├── parser.py         # log line → ParsedEvent (the most critical file)
│   ├── main.py           # entry point
│   └── modes/            # tail.py · http_ingest.py · s3_poll.py
├── backend/               # Python — FastAPI
│   ├── main.py
│   ├── config.py          # all env vars (pydantic-settings)
│   ├── database.py        # async SQLAlchemy engine
│   ├── models/            # ORM: charger · event · anomaly · alert · digest
│   ├── schemas/            # Pydantic I/O shapes
│   ├── routers/            # ingest · chargers · events · transactions · anomalies · ws
│   ├── agents/              # LangGraph anomaly classifier (M2)
│   │   ├── graph.py         # detect → enrich → END
│   │   ├── rules.py         # deterministic F01–F12 trigger logic
│   │   ├── nodes.py         # detect_node / enrich_node
│   │   ├── llm.py           # provider switch: gemini | anthropic | openai
│   │   └── prompts/          # LLM enrichment prompt templates
│   ├── workers/             # classifier_worker.py — runs the graph after each ingest
│   └── websocket/            # manager.py — in-process WS broadcaster (no Redis yet)
├── dashboard/              # React + Vite + TS — live ops dashboard (M4)
│   └── src/
│       ├── App.tsx           # 2×2 grid: chargers · anomalies · events · transactions
│       ├── hooks/useWebSocket.ts
│       └── components/        # ChargerGrid · AnomalyTable · EventFeed · TransactionList
├── migrations/             # Alembic — 001 initial schema … 004 nullable message_type
├── docker-compose.yml      # postgres + redis + backend
├── Makefile
└── .env.example
```

---

## Prerequisites

- Python 3.12+
- Node.js 18+ (for the dashboard)
- PostgreSQL 16 (running with `urjza` user)
- Redis 7+ (provisioned via Docker; not yet used by the app — reserved for future cross-process pub/sub)
- The Go CSMS binary (`cs`) from `../cp-cs`

---

## Quick start

### 1. Environment

```bash
cp .env.example .env
# Edit .env — set at minimum:
#   DATABASE_URL=postgresql+asyncpg://urjza:<password>@localhost:5432/urjza_ops
#   INTERNAL_SECRET=any-random-string
```

If you are using the existing Docker postgres from another project in this workspace,
the credentials are typically `urjza:urjza_dev`. Update DATABASE_URL accordingly.

For the anomaly classifier (M2) to enrich detections, set an LLM key — `GEMINI_API_KEY`
(default provider), or switch `LLM_PROVIDER` to `anthropic` / `openai` and set the
matching key. Without a key, enrichment silently falls back to the rule's default
hypothesis (detection still works).

### 2. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate

pip install -r backend/requirements.txt
pip install -r collector/requirements.txt
pip install pytest  # for tests
```

Or with Make:

```bash
make install
```

Dashboard dependencies:

```bash
cd dashboard && npm install
```

### 3. Create the database schema

```bash
# If the database and user already exist:
DATABASE_URL=postgresql+asyncpg://urjza:urjza_dev@localhost:5432/urjza_ops \
  alembic upgrade head

# First time setup with Docker:
make infra        # starts postgres + redis via docker-compose
make migrate      # runs alembic upgrade head
```

If the database already has tables from a prior project, stamp the revision:

```bash
alembic stamp head
```

### 4. Start the backend

```bash
# Terminal 1
source .venv/bin/activate
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Verify:
```bash
curl http://localhost:8000/health   # → {"status": "ok"}
curl http://localhost:8000/api/v1/chargers  # → []
```

### 5. Start the dashboard

```bash
# Terminal 2
cd dashboard
npm run dev
# → http://localhost:5173 (proxies /api and /ws to :8000)
```

### 6. Run the collector (stdin pipe mode)

```bash
# Terminal 3 — from the cp-cs directory
cd ../cp-cs
./cs 2>&1 | BACKEND_INGEST_URL=http://localhost:8000/ingest \
             INTERNAL_SECRET=dev-secret \
             ../<this-dir>/.venv/bin/python -m collector.main --mode stdin
```

Or set `INTERNAL_SECRET` in your `.env` and run from this directory:

```bash
source .venv/bin/activate
# In one shell: start the CSMS and pipe to collector
cd ../cp-cs && ./cs 2>&1 | (cd ../ocpp_logops && python -m collector.main --mode stdin)
```

After a charge point connects, the dashboard updates live over WebSocket. You can also
poll the REST API directly:

```bash
curl http://localhost:8000/api/v1/chargers
# → [{"id": "CP-001", "is_online": true, "connectors": [...]}]

curl "http://localhost:8000/api/v1/events?cp_id=CP-001&limit=20"
# → last 20 events for CP-001

curl http://localhost:8000/api/v1/anomalies?status=shadow
# → shadow-mode anomaly detections (no alerts sent yet)
```

---

## Running tests

```bash
# Parser unit tests — all 12 log patterns
make test-parser
# or:
pytest collector/tests/test_parser.py -v

# All tests
make test
```

Parser tests cover every log pattern (server_start, cp_connected, cp_disconnected,
boot_notification, authorize, status_update, start_transaction, stop_transaction,
meter_values, data_transfer, encoding_error, server_error) plus malformed/unknown lines.
The parser never raises — unknown lines always return `event_type="unknown"`.

---

## API reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Healthcheck |
| `POST` | `/ingest` | Receive ParsedEvent from collector (internal, requires `X-Internal-Token`) |
| `GET` | `/api/v1/chargers` | List all chargers with connector states |
| `GET` | `/api/v1/chargers/{id}` | Single charger detail |
| `GET` | `/api/v1/events` | Event history — query params: `cp_id`, `event_type`, `since`, `until`, `limit` |
| `GET` | `/api/v1/transactions/active` | List currently open charging sessions |
| `GET` | `/api/v1/anomalies` | List anomaly detections — query params: `status` (`shadow`/`active`/`resolved`), `cp_id`, `limit` |
| `WS` | `/ws` | Live push: `event_ingested`, `charger_update`, `anomaly_shadow` |

---

## CSMS admin API (from `../cp-cs`)

The Go Central System exposes these endpoints at `http://localhost:8080`:

| Method | Path | Body |
|--------|------|------|
| `GET` | `/api/chargepoints` | — |
| `POST` | `/api/remote-start` | `{"chargePointId", "idTag", "connectorId?"}` |
| `POST` | `/api/remote-stop` | `{"chargePointId", "transactionId"}` |
| `POST` | `/api/reset` | `{"chargePointId", "type": "Soft"\|"Hard"}` |
| `POST` | `/api/unlock` | `{"chargePointId", "connectorId"}` |

---

## Collector modes

| Mode | How to activate | Use case |
|------|----------------|----------|
| `stdin` | `./cs 2>&1 \| python -m collector.main` | Local dev — pipe CSMS stdout |
| `tail` | `COLLECTOR_MODE=tail LOG_FILE_PATH=/var/log/csms.log` | CSMS writes to a log file |
| `http` | `COLLECTOR_MODE=http` | CPO forwards via fluentd/vector/curl |
| `s3` | `COLLECTOR_MODE=s3 S3_BUCKET=...` | CPO drops rotated logs to S3 |

CPO integration (one shell command):
```bash
tail -F /var/log/csms/csms.log | curl -s -X POST \
  https://your-urjza-instance.com/ingest/lines \
  -H "X-API-Key: {customer_key}" \
  --data-binary @-
```

---

## Anomaly classifier (M2 — shadow mode)

Every ingested event kicks off a background LangGraph run (`backend/workers/classifier_worker.py`):

1. **`detect`** — deterministic rule checks against the trigger event, the CP's last 30 min
   of events, its open transactions, and (for cross-charger checks) recent fleet-wide
   `status_update` events. Rules live in `backend/agents/rules.py`.
2. **`enrich`** — for each detection, an LLM call fills in a human-readable hypothesis and
   recommended action (`backend/agents/prompts/classifier.py`). Falls back to the rule's
   default hypothesis if the LLM call fails.

Detections below `confidence < 0.6` are dropped. Everything else is persisted to the
`anomalies` table with `status="shadow"` and broadcast to the dashboard — **no alerts are
sent yet**; that's M3.

| Code | Name | Trigger | Severity |
|------|------|---------|----------|
| F01 | Connector offline | `status_update` with `status=Faulted`/`Unavailable` | P0 |
| F02 | Heartbeat timeout | No events for >3× expected heartbeat interval | P0 — *not implemented (needs a scheduler, M5)* |
| F03 | Auth failure loop | ≥3 `authorize` events, no `start_transaction` in 10 min | P1 |
| F04 | Transaction start fail | `authorize` not followed by `start_transaction` in 3 min | P1 |
| F05 | Error code fault | `status_update` with `error_code ≠ NoError` | P0 |
| F06 | Billing gap | `start_transaction` open >2 hrs with no `stop_transaction` | P1 |
| F07 | Repeated disconnects | `cp_disconnected` ≥3 times in 30 min, same CP | P1 |
| F08 | Meter values missing | Active transaction >15 min, no `meter_values` | P2 |
| F09 | Connection flapping | `cp_disconnected` immediately after `cp_connected` | P1 |
| F10 | Connector degradation | ≥3 `Faulted` status updates in the current 30-min window | P2 |
| F11 | Multi-charger cascade | F01 on ≥3 chargers within 5 min | P0 |
| F12 | Abnormal stop reason | `stop_transaction` reason=`PowerLoss`/`EVDisconnected`/`HardReset` | P1 |

**Severity routing (deterministic — no LLM, not yet wired up):**
- P0: Slack (urgent) + Jira (highest) + WhatsApp oncall
- P1: Slack + Jira (high)
- P2: Digest only — no immediate alert

---

## Dashboard (M4)

React + Vite + TypeScript, no UI framework. A single 2×2 grid:

- **Charger grid** — online/offline state, refreshed via REST poll (10s) + live `charger_update` WS events
- **Anomaly table** — shadow detections, live via `anomaly_shadow` WS events
- **Event feed** — raw ingested events, live via `event_ingested` WS events
- **Transaction list** — open charging sessions, REST poll only

The WebSocket manager (`backend/websocket/manager.py`) is an in-process singleton — it
broadcasts to all connections held by the single backend process. It does **not** use
Redis pub/sub, so it won't fan out correctly across multiple backend replicas yet.

---

## Environment variables

Copy `.env.example` to `.env`. Key variables:

| Variable | Required | Description |
|----------|----------|--------------|
| `DATABASE_URL` | yes | asyncpg DSN |
| `INTERNAL_SECRET` | yes | Shared secret between collector and backend |
| `COLLECTOR_MODE` | no | `stdin` (default) \| `tail` \| `http` \| `s3` |
| `BACKEND_INGEST_URL` | no | Default: `http://localhost:8000/ingest` |
| `LLM_PROVIDER` | no | `gemini` (default) \| `anthropic` \| `openai` — used by the M2 classifier's enrichment step |
| `GEMINI_API_KEY` | no | Default LLM provider |
| `ANTHROPIC_API_KEY` | no | Alternative LLM provider |
| `OPENAI_API_KEY` | no | Alternative LLM provider |
| `LANGCHAIN_API_KEY` | no | LangSmith tracing (cloud), project `urjza-ops-intelligence` |
| `REDIS_URL` | no | Provisioned but not consumed by the app yet |
| `SLACK_BOT_TOKEN` | M3 | Slack alerting — not yet implemented |
| `JIRA_*` / `WHATSAPP_*` | Phase 2 | Not yet implemented |

---

## Milestones

| Milestone | Status | What it delivers |
|-----------|--------|-----------------|
| **M1** | Done | Log parsing + DB ingestion |
| **M2** | Done (shadow mode) | LangGraph anomaly classifier (F01, F03–F12), persisted with `status="shadow"`, no alerts sent |
| **M3** | Planned | Root cause analysis refinement + Slack alerts (routing table exists, not wired up) |
| **M4** | Done | React ops dashboard with live WebSocket updates |
| **M5** | Planned | F02 heartbeat-timeout detection (needs a scheduler) + daily digest (07:00 IST) |
| **M6** | Planned | Production hardening, Redis-backed WS fan-out, full Docker Compose stack |

---

## Acceptance checklist

**M1**
- [x] `./cs 2>&1 | python -m collector.main --mode stdin` runs without errors
- [x] Every log line from CP-001 appears in `ocpp_events` within 2 seconds
- [x] `GET /api/v1/chargers` returns CP-001 with online status and connector states
- [x] `GET /api/v1/events?cp_id=CP-001&limit=20` returns last 20 events
- [x] Parser unit tests: 41/41 passing (all 12 patterns + malformed lines)
- [x] Unknown log lines → `event_type="unknown"`, never dropped, never crash

**M2**
- [x] Classifier runs as a background task after every `/ingest` call
- [x] F01, F03–F12 detection logic implemented and rule-tested
- [x] LLM enrichment adds hypothesis + recommended action, with graceful fallback on failure
- [x] Detections persisted to `anomalies` table with `status="shadow"`; confidence < 0.6 dropped
- [ ] F02 (heartbeat timeout) — requires a scheduler, deferred to M5

**M4**
- [x] Dashboard shows live chargers, anomalies, events, and active transactions
- [x] WebSocket reconnect indicator ("Live" / "Reconnecting…")

> Note: `connectors: []` is expected until the CP sends a `StatusNotification`.
> Connector state populates on `status_update` events.
