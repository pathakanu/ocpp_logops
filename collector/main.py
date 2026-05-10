"""
Urjza log collector — entry point.

Modes (set via COLLECTOR_MODE env var or --mode CLI flag):
  stdin  — read from piped stdin: ./cs 2>&1 | python collector/main.py
  tail   — tail a log file (LOG_FILE_PATH required)
  http   — HTTP receiver for CPO log forwarding
  s3     — poll S3 bucket for rotated log files
"""
import argparse
import asyncio
import logging
import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()  # picks up .env from cwd or any parent directory

# Make sure the package root is importable when run as a script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collector.parser import parse_line, ParsedEvent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [collector] %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

BACKEND_URL = os.environ.get("BACKEND_INGEST_URL", "http://localhost:8000/ingest")
INTERNAL_SECRET = os.environ.get("INTERNAL_SECRET", "")

# In-memory retry queue for when the backend is temporarily unavailable.
_retry_queue: asyncio.Queue = asyncio.Queue(maxsize=10_000)


async def emit_event(event: ParsedEvent) -> None:
    payload = event.model_dump(mode="json")
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    BACKEND_URL,
                    json=payload,
                    headers={"X-Internal-Token": INTERNAL_SECRET},
                )
                resp.raise_for_status()
                return
        except Exception as exc:
            if attempt == 2:
                logger.warning("emit failed after 3 attempts (%s), queuing: %s", exc, event.event_type)
                try:
                    _retry_queue.put_nowait(event)
                except asyncio.QueueFull:
                    logger.error("retry queue full, dropping event")
            else:
                await asyncio.sleep(0.5 * (attempt + 1))


async def retry_worker() -> None:
    """Drain the retry queue when the backend recovers."""
    while True:
        event = await _retry_queue.get()
        await emit_event(event)
        _retry_queue.task_done()


async def on_line(raw: str) -> None:
    event = parse_line(raw)
    logger.debug("parsed: %s cp=%s", event.event_type, event.cp_id)
    await emit_event(event)


def resolve_mode() -> str:
    parser = argparse.ArgumentParser(description="Urjza OCPP log collector")
    parser.add_argument(
        "--mode",
        choices=["stdin", "tail", "http", "s3"],
        default=None,
        help="Collection mode (overrides COLLECTOR_MODE env var)",
    )
    args, _ = parser.parse_known_args()
    return args.mode or os.environ.get("COLLECTOR_MODE", "stdin")


async def run() -> None:
    mode = resolve_mode()
    logger.info("starting collector in mode=%s backend=%s", mode, BACKEND_URL)

    asyncio.create_task(retry_worker())

    if mode == "stdin":
        from collector.modes.tail import tail_stdin
        await tail_stdin(on_line)

    elif mode == "tail":
        filepath = os.environ.get("LOG_FILE_PATH", "")
        if not filepath:
            logger.error("LOG_FILE_PATH must be set for tail mode")
            sys.exit(1)
        from collector.modes.tail import tail_file
        await tail_file(filepath, on_line)

    elif mode == "http":
        from collector.modes.http_ingest import run_http_receiver
        await run_http_receiver(on_line)

    elif mode == "s3":
        from collector.modes.s3_poll import poll_s3
        await poll_s3(on_line)

    else:
        logger.error("unknown mode: %s", mode)
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logger.info("collector stopped")
