"""
Parser unit tests — one test per log pattern from Section 2 of the spec.
Each test covers: happy path, field values, and that malformed lines never raise.
"""
import pytest
from datetime import datetime

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from collector.parser import parse_line, ParsedEvent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ts(date="2024/01/15", time="10:30:00"):
    return f"{date} {time}"


def _line(msg: str, date="2024/01/15", time="10:30:00"):
    return f"{_ts(date, time)} {msg}"


# ---------------------------------------------------------------------------
# Server start
# ---------------------------------------------------------------------------

class TestServerStart:
    def test_listening_line(self):
        raw = _line("Central System: listening for charge points on ws://0.0.0.0:8887/{ws}")
        e = parse_line(raw)
        assert e.event_type == "server_start"
        assert e.raw_line == raw
        assert e.cp_id is None

    def test_ui_line(self):
        raw = _line("Central system UI: available at http://localhost:8080")
        e = parse_line(raw)
        assert e.event_type == "server_start"

    def test_timestamp_parsed(self):
        raw = _line("Central System: listening for charge points on ws://0.0.0.0:8887/{ws}", "2024/06/01", "09:00:00")
        e = parse_line(raw)
        assert e.timestamp == datetime(2024, 6, 1, 9, 0, 0)


# ---------------------------------------------------------------------------
# CP connected
# ---------------------------------------------------------------------------

class TestCPConnected:
    def test_happy_path(self):
        raw = _line("charge point connected: CP-001 (192.168.1.42)")
        e = parse_line(raw)
        assert e.event_type == "cp_connected"
        assert e.cp_id == "CP-001"
        assert e.ip_address == "192.168.1.42"

    def test_ipv6_address(self):
        raw = _line("charge point connected: CP-002 ([::1]:54321)")
        e = parse_line(raw)
        assert e.event_type == "cp_connected"
        assert e.cp_id == "CP-002"
        assert e.ip_address == "[::1]:54321"

    def test_missing_ip_fallback(self):
        # Malformed — no parens → should not crash
        raw = _line("charge point connected: CP-003")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")
        assert e.cp_id is None


# ---------------------------------------------------------------------------
# CP disconnected
# ---------------------------------------------------------------------------

class TestCPDisconnected:
    def test_happy_path(self):
        raw = _line("charge point disconnected: CP-001")
        e = parse_line(raw)
        assert e.event_type == "cp_disconnected"
        assert e.cp_id == "CP-001"
        assert e.ip_address is None

    def test_trailing_whitespace(self):
        raw = _line("charge point disconnected: CP-001   ")
        e = parse_line(raw)
        # strip() in parse_line should handle trailing spaces on raw, message match is fine
        assert e.event_type in ("cp_disconnected", "unknown")


# ---------------------------------------------------------------------------
# Boot notification
# ---------------------------------------------------------------------------

class TestBootNotification:
    def test_happy_path(self):
        raw = _line("Charge Point CP-001 booted. Model=GoOCPP-Charger Vendor=OpenChargeAlliance")
        e = parse_line(raw)
        assert e.event_type == "boot_notification"
        assert e.cp_id == "CP-001"
        assert e.model == "GoOCPP-Charger"
        assert e.vendor == "OpenChargeAlliance"

    def test_vendor_with_spaces(self):
        raw = _line("Charge Point CP-001 booted. Model=AC-22kW Vendor=Bolt Energy Systems")
        e = parse_line(raw)
        assert e.event_type == "boot_notification"
        assert e.vendor == "Bolt Energy Systems"

    def test_malformed_no_model(self):
        raw = _line("Charge Point CP-001 booted.")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")  # no crash


# ---------------------------------------------------------------------------
# Authorize
# ---------------------------------------------------------------------------

class TestAuthorize:
    def test_happy_path(self):
        raw = _line("Authorize requested by CP-001 for idTag=RFID-ABC123")
        e = parse_line(raw)
        assert e.event_type == "authorize"
        assert e.cp_id == "CP-001"
        assert e.id_tag == "RFID-ABC123"

    def test_numeric_id_tag(self):
        raw = _line("Authorize requested by CP-002 for idTag=0001234567")
        e = parse_line(raw)
        assert e.event_type == "authorize"
        assert e.id_tag == "0001234567"

    def test_malformed(self):
        raw = _line("Authorize requested by CP-001")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Status update
# ---------------------------------------------------------------------------

class TestStatusUpdate:
    def test_available(self):
        raw = _line("Status update from CP-001: connector 1 status=Available error=NoError")
        e = parse_line(raw)
        assert e.event_type == "status_update"
        assert e.cp_id == "CP-001"
        assert e.connector_id == 1
        assert e.status == "Available"
        assert e.error_code == "NoError"

    def test_faulted(self):
        raw = _line("Status update from CP-001: connector 1 status=Faulted error=GroundFailure")
        e = parse_line(raw)
        assert e.event_type == "status_update"
        assert e.status == "Faulted"
        assert e.error_code == "GroundFailure"

    def test_connector_2(self):
        raw = _line("Status update from CP-002: connector 2 status=Charging error=NoError")
        e = parse_line(raw)
        assert e.connector_id == 2

    def test_malformed_missing_error(self):
        raw = _line("Status update from CP-001: connector 1 status=Available")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Start transaction
# ---------------------------------------------------------------------------

class TestStartTransaction:
    def test_happy_path(self):
        raw = _line("StartTransaction from CP-001: connector 1 idTag=RFID-ABC123")
        e = parse_line(raw)
        assert e.event_type == "start_transaction"
        assert e.cp_id == "CP-001"
        assert e.connector_id == 1
        assert e.id_tag == "RFID-ABC123"

    def test_connector_3(self):
        raw = _line("StartTransaction from CP-003: connector 3 idTag=TAG-999")
        e = parse_line(raw)
        assert e.connector_id == 3

    def test_malformed(self):
        raw = _line("StartTransaction from CP-001: connector idTag=TAG")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Stop transaction
# ---------------------------------------------------------------------------

class TestStopTransaction:
    def test_happy_path(self):
        raw = _line("StopTransaction from CP-001: transaction 1716800000 reason=Local")
        e = parse_line(raw)
        assert e.event_type == "stop_transaction"
        assert e.cp_id == "CP-001"
        assert e.transaction_id == 1716800000
        assert e.stop_reason == "Local"

    def test_power_loss(self):
        raw = _line("StopTransaction from CP-001: transaction 12345 reason=PowerLoss")
        e = parse_line(raw)
        assert e.stop_reason == "PowerLoss"

    def test_ev_disconnected(self):
        raw = _line("StopTransaction from CP-002: transaction 99 reason=EVDisconnected")
        e = parse_line(raw)
        assert e.stop_reason == "EVDisconnected"

    def test_malformed(self):
        raw = _line("StopTransaction from CP-001 transaction reason=Local")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Meter values
# ---------------------------------------------------------------------------

class TestMeterValues:
    def test_single_entry(self):
        raw = _line("Received MeterValues from CP-001 for connector 1 (1 entry)")
        e = parse_line(raw)
        assert e.event_type == "meter_values"
        assert e.cp_id == "CP-001"
        assert e.connector_id == 1
        assert e.entry_count == 1

    def test_multiple_entries(self):
        raw = _line("Received MeterValues from CP-001 for connector 1 (5 entries)")
        e = parse_line(raw)
        assert e.entry_count == 5

    def test_malformed(self):
        raw = _line("Received MeterValues from CP-001 for connector 1")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Data transfer
# ---------------------------------------------------------------------------

class TestDataTransfer:
    def test_happy_path(self):
        raw = _line("Received DataTransfer from CP-001 vendorId=com.example messageId=FirmwareStatus")
        e = parse_line(raw)
        assert e.event_type == "data_transfer"
        assert e.cp_id == "CP-001"

    def test_malformed(self):
        raw = _line("Received DataTransfer from CP-001 vendorId=com.example")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")


# ---------------------------------------------------------------------------
# Encoding error
# ---------------------------------------------------------------------------

class TestEncodingError:
    def test_happy_path(self):
        raw = _line("failed to encode JSON response: json: unsupported value: NaN")
        e = parse_line(raw)
        assert e.event_type == "encoding_error"
        assert "NaN" in e.error_detail

    def test_detail_preserved(self):
        raw = _line("failed to encode JSON response: some complex error message here")
        e = parse_line(raw)
        assert e.error_detail == "some complex error message here"


# ---------------------------------------------------------------------------
# Server error (catch-all for lines containing "error" not matching above)
# ---------------------------------------------------------------------------

class TestServerError:
    def test_generic_error(self):
        raw = _line("http server stopped: connection error on port 8080")
        e = parse_line(raw)
        assert e.event_type == "server_error"
        assert e.error_detail is not None

    def test_panic_message(self):
        raw = _line("goroutine 1 [running]: runtime error: index out of range")
        e = parse_line(raw)
        assert e.event_type == "server_error"


# ---------------------------------------------------------------------------
# Malformed / unknown lines — must NEVER raise
# ---------------------------------------------------------------------------

class TestMalformed:
    def test_no_timestamp(self):
        raw = "some random line with no timestamp"
        e = parse_line(raw)
        assert e.event_type == "unknown"
        assert e.raw_line == raw

    def test_empty_line(self):
        e = parse_line("")
        assert e.event_type == "unknown"

    def test_whitespace_only(self):
        e = parse_line("   \t  ")
        assert e.event_type == "unknown"

    def test_truncated_line(self):
        raw = _line("charge point connected: ")
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")
        assert e.cp_id is None

    def test_raw_line_always_preserved(self):
        raw = "2024/01/15 10:30:00 completely unknown message type xyz"
        e = parse_line(raw)
        assert e.raw_line == raw

    def test_unicode_in_line(self):
        raw = _line("charge point disconnected: CP-électrique-01")
        e = parse_line(raw)
        assert isinstance(e, ParsedEvent)  # no exception

    def test_very_long_line(self):
        long_msg = "X" * 10_000
        raw = f"2024/01/15 10:30:00 {long_msg}"
        e = parse_line(raw)
        assert e.event_type in ("unknown", "server_error")
        assert e.raw_line == raw
