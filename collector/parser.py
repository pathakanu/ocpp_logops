"""
Log parser: converts raw CSMS log lines into structured ParsedEvent objects.
Never raises — unknown or malformed lines get event_type='unknown'.
"""
import re
from datetime import datetime
from typing import Optional, Literal

from pydantic import BaseModel

EventType = Literal[
    "server_start",
    "cp_connected",
    "cp_disconnected",
    "boot_notification",
    "authorize",
    "status_update",
    "start_transaction",
    "stop_transaction",
    "meter_values",
    "data_transfer",
    "encoding_error",
    "server_error",
    "unknown",
]


class ParsedEvent(BaseModel):
    raw_line: str
    timestamp: datetime
    event_type: EventType
    cp_id: Optional[str] = None
    connector_id: Optional[int] = None

    # boot_notification
    model: Optional[str] = None
    vendor: Optional[str] = None

    # authorize / start_transaction
    id_tag: Optional[str] = None

    # status_update
    status: Optional[str] = None
    error_code: Optional[str] = None

    # stop_transaction
    transaction_id: Optional[int] = None
    stop_reason: Optional[str] = None

    # meter_values
    entry_count: Optional[int] = None

    # connection
    ip_address: Optional[str] = None

    # errors
    error_detail: Optional[str] = None


_TIMESTAMP_RE = re.compile(r'^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) (.+)$')

# Each entry: (event_type, compiled_pattern, field_extractor)
# Order matters — most specific first.
_PATTERNS = [
    (
        "cp_connected",
        re.compile(r'^charge point connected: (\S+) \(([^)]+)\)$'),
        lambda m: {"cp_id": m.group(1), "ip_address": m.group(2)},
    ),
    (
        "cp_disconnected",
        re.compile(r'^charge point disconnected: (\S+)$'),
        lambda m: {"cp_id": m.group(1)},
    ),
    (
        "boot_notification",
        re.compile(r'^Charge Point (\S+) booted\. Model=(\S+) Vendor=(.+)$'),
        lambda m: {"cp_id": m.group(1), "model": m.group(2), "vendor": m.group(3).strip()},
    ),
    (
        "authorize",
        re.compile(r'^Authorize requested by (\S+) for idTag=(\S+)$'),
        lambda m: {"cp_id": m.group(1), "id_tag": m.group(2)},
    ),
    (
        "status_update",
        re.compile(r'^Status update from (\S+): connector (\d+) status=(\S+) error=(\S+)$'),
        lambda m: {
            "cp_id": m.group(1),
            "connector_id": int(m.group(2)),
            "status": m.group(3),
            "error_code": m.group(4),
        },
    ),
    (
        "start_transaction",
        re.compile(r'^StartTransaction from (\S+): connector (\d+) idTag=(\S+)$'),
        lambda m: {
            "cp_id": m.group(1),
            "connector_id": int(m.group(2)),
            "id_tag": m.group(3),
        },
    ),
    (
        "stop_transaction",
        re.compile(r'^StopTransaction from (\S+): transaction (\d+) reason=(\S+)$'),
        lambda m: {
            "cp_id": m.group(1),
            "transaction_id": int(m.group(2)),
            "stop_reason": m.group(3),
        },
    ),
    (
        "meter_values",
        re.compile(r'^Received MeterValues from (\S+) for connector (\d+) \((\d+) (?:entry|entries)\)$'),
        lambda m: {
            "cp_id": m.group(1),
            "connector_id": int(m.group(2)),
            "entry_count": int(m.group(3)),
        },
    ),
    (
        "data_transfer",
        re.compile(r'^Received DataTransfer from (\S+) vendorId=(\S+) messageId=(\S+)$'),
        lambda m: {"cp_id": m.group(1)},
    ),
    (
        "encoding_error",
        re.compile(r'^failed to encode JSON response: (.+)$'),
        lambda m: {"error_detail": m.group(1)},
    ),
    (
        "server_start",
        re.compile(r'^Central [Ss]ystem[:\s]'),
        lambda m: {},
    ),
]


def parse_line(raw: str) -> ParsedEvent:
    """Parse one log line. Never raises — unrecognised lines become event_type='unknown'."""
    stripped = raw.strip()
    m = _TIMESTAMP_RE.match(stripped)
    if not m:
        return ParsedEvent(
            raw_line=raw,
            timestamp=datetime.utcnow(),
            event_type="unknown",
            error_detail=stripped or "<empty line>",
        )

    ts_str, message = m.group(1), m.group(2)
    try:
        ts = datetime.strptime(ts_str, "%Y/%m/%d %H:%M:%S")
    except ValueError:
        ts = datetime.utcnow()

    for event_type, pattern, extractor in _PATTERNS:
        pm = pattern.match(message)
        if pm:
            try:
                fields = extractor(pm)
            except Exception:
                fields = {}
            return ParsedEvent(
                raw_line=raw,
                timestamp=ts,
                event_type=event_type,
                **fields,
            )

    # Contains "error" but matched no specific pattern → server_error
    if "error" in message.lower():
        return ParsedEvent(
            raw_line=raw,
            timestamp=ts,
            event_type="server_error",
            error_detail=message,
        )

    return ParsedEvent(
        raw_line=raw,
        timestamp=ts,
        event_type="unknown",
        error_detail=message,
    )
