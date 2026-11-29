"""Newline-delimited stdio transport."""

import atexit
from datetime import datetime, timezone
import json
import logging
import os
import re
import sys
import traceback


_LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_debug.log")
_METHODS = frozenset(("initialize", "notifications/initialized", "ping",
                      "tools/list", "tools/call"))
_VERSION = re.compile(r"\d{4}-\d{2}-\d{2}\Z", re.ASCII)


def _diagnostic(message):
    """Write diagnostics without letting logging failures affect the transport."""
    try:
        with open(_LOG_PATH, "a", encoding="utf-8") as log:
            log.write(f"{datetime.now(timezone.utc).isoformat()} {message}\n")
            log.flush()
    except Exception:
        pass


def _exception(exc_info):
    exc_type, _, tb = exc_info
    frames = traceback.extract_tb(tb)
    _diagnostic("Exception: " + exc_type.__name__)
    for frame in frames:
        _diagnostic(f"Traceback: {frame.filename}:{frame.lineno} in {frame.name}")


_diagnostic("Process startup")
_diagnostic(f"Current working directory: {os.getcwd()!r}")
_diagnostic(f"Python executable: {sys.executable!r}")
_diagnostic(f"Python module search path: {sys.path!r}")
atexit.register(_diagnostic, "Process termination")

try:
    from .protocol import Protocol
except BaseException:
    _exception(sys.exc_info())
    raise

_diagnostic("Successful import: mcp_server.protocol")


class _ExceptionHandler(logging.Handler):
    def emit(self, record):
        if record.exc_info:
            _exception(record.exc_info)


def _log_request(line):
    try:
        message = json.loads(line)
        if not isinstance(message, dict):
            return
        method = message.get("method")
        _diagnostic(f"Incoming MCP method: {method if isinstance(method, str) and method in _METHODS else '<unrecognized>'}")
        if method == "initialize":
            params = message.get("params")
            version = params.get("protocolVersion") if isinstance(params, dict) else None
            safe_version = version if isinstance(version, str) and _VERSION.fullmatch(version) else "<invalid or absent>"
            _diagnostic(f"Requested protocol version: {safe_version}")
    except (ValueError, RecursionError):
        pass


def serve(input_stream, output_stream):
    handler = _ExceptionHandler()
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    try:
        protocol = Protocol()
        for line in input_stream:
            _log_request(line)
            response = protocol.handle_line(line)
            if response is not None:
                status = "error" if "error" in response else "success"
                output_stream.write(json.dumps(response, ensure_ascii=True, allow_nan=False) + "\n")
                output_stream.flush()
                _diagnostic(f"Outgoing response status: {status}")
        _diagnostic("stdin EOF")
    except BaseException:
        _exception(sys.exc_info())
        raise
    finally:
        root_logger.removeHandler(handler)


def main():
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
