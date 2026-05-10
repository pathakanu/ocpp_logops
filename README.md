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
  LangGraph agents classify anomalies (M2+)
         ↓
  Slack alerts, ops dashboard, daily digest
```

The only integration ask to any CPO: "Pipe your CSMS stdout to our collector."

---

## Project structure

```
ocpp_logops/
├── collector/           # Python — log ingestion (stdin / file / HTTP / S3)
│   ├── parser.py        # log line → ParsedEvent (the most critical file)
│   ├── main.py          # entry point
│   └── modes/           # tail.py · http_ingest.py · s3_poll.py
├── backend/             # Python — FastAPI
│   ├── main.py
│   ├── config.py        # all env vars (pydantic-settings)
│   ├── database.py      # async SQLAlchemy engine
│   ├── models/          # ORM: charger · event · anomaly · alert · digest
│   ├── schemas/         # Pydantic I/O shapes
│   └── routers/         # ingest · chargers · events · (anomalies · actions M2+)
├── migrations/          # Alembic — version 001_initial_schema
├── docker-compose.yml   # postgres + redis + backend
├── Makefile
└── .env.example
```

---

## Prerequisites

- Python 3.12+
- PostgreSQL 16 (running with `urjza` user)
- Redis 7+ (for M2+ pub/sub; optional for M1)
- The Go CSMS binary (`cs`) from `../cp-cs`

---

## Quick start — M1 (log pipeline only)

### 1. Environment

```bash
cp .env.example .env
# Edit .env — set at minimum:
#   DATABASE_URL=postgresql+asyncpg://urjza:<password>@localhost:5432/urjza_ops
#   INTERNAL_SECRET=any-random-string
```

If you are using the existing Docker postgres from another project in this workspace,
the credentials are typically `urjza:urjza_dev`. Update DATABASE_URL accordingly.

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

### 5. Run the collector (stdin pipe mode)

```bash
# Terminal 2 — from the cp-cs directory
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

After a charge point connects:
```bash
curl http://localhost:8000/api/v1/chargers
# → [{"id": "CP-001", "is_online": true, "connectors": [...]}]

curl "http://localhost:8000/api/v1/events?cp_id=CP-001&limit=20"
# → last 20 events for CP-001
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

## API reference (M1)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Healthcheck |
| `POST` | `/ingest` | Receive ParsedEvent from collector (internal, requires `X-Internal-Token`) |
| `GET` | `/api/v1/chargers` | List all chargers with connector states |
| `GET` | `/api/v1/chargers/{id}` | Single charger detail |
| `GET` | `/api/v1/events` | Event history — query params: `cp_id`, `event_type`, `since`, `until`, `limit` |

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

## Environment variables

Copy `.env.example` to `.env`. Key variables for M1:

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | yes | asyncpg DSN |
| `INTERNAL_SECRET` | yes | Shared secret between collector and backend |
| `COLLECTOR_MODE` | no | `stdin` (default) \| `tail` \| `http` \| `s3` |
| `BACKEND_INGEST_URL` | no | Default: `http://localhost:8000/ingest` |
| `LLM_PROVIDER` | M2+ | `gemini` (default) \| `anthropic` \| `openai` |
| `GEMINI_API_KEY` | M2+ | Default LLM provider |
| `ANTHROPIC_API_KEY` | M2+ | Alternative LLM provider |
| `SLACK_BOT_TOKEN` | M3+ | Slack alerting |
| `LANGCHAIN_API_KEY` | M2+ | LangSmith tracing (cloud) |

---

## Milestones

| Milestone | Status | What it delivers |
|-----------|--------|-----------------|
| **M1** | In progress | Log parsing + DB ingestion, no agents |
| **M2** | Planned | Anomaly classifier (shadow mode, no alerts) |
| **M3** | Planned | Root cause analysis + Slack alerts |
| **M4** | Planned | React ops dashboard with live WebSocket |
| **M5** | Planned | Daily digest (07:00 IST APScheduler) |
| **M6** | Planned | Production hardening, Docker Compose full stack |

---

## M1 acceptance checklist

- [x] `./cs 2>&1 | python -m collector.main --mode stdin` runs without errors
- [x] Every log line from CP-001 appears in `ocpp_events` within 2 seconds
- [x] `GET /api/v1/chargers` returns CP-001 with online status and connector states
- [x] `GET /api/v1/events?cp_id=CP-001&limit=20` returns last 20 events
- [x] Parser unit tests: 41/41 passing (all 12 patterns + malformed lines)
- [x] Unknown log lines → `event_type="unknown"`, never dropped, never crash

> Note: `connectors: []` is expected until the CP sends a `StatusNotification`.
> Connector state populates on `status_update` events.
