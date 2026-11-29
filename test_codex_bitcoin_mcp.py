"""Manual live Codex Bitcoin MCP integration test.

Run from the project root after exiting the current Codex session:
    python3 test_codex_bitcoin_mcp.py
"""

import json
import math
import subprocess
import threading
import time
from datetime import datetime
from unittest.mock import patch

from mcp_server.http_transport import MCPHTTPServer
from mcp_server.protocol import Protocol


def display_output(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def validate_market_response(response):
    """Validate the MCP response and enough data to support an analysis."""
    if not isinstance(response, dict) or "error" in response:
        return False, "The tool call returned a JSON-RPC error."
    result = response.get("result")
    if not isinstance(result, dict):
        return False, "The tool call did not return an MCP result."
    if result.get("isError"):
        return False, "The market data tool reported an acquisition or analysis error."
    try:
        content = result["content"]
        if not isinstance(content, list) or len(content) != 1 or content[0]["type"] != "text":
            raise ValueError("expected one text content item")
        data = json.loads(content[0]["text"])
        if not isinstance(data, dict) or data.get("market") != "BTC-EUR" or data.get("source") != "Bitvavo":
            raise ValueError("unexpected market or source")
        for key in ("data_retrieved_at_utc", "calculated_at_utc", "latest_completed_candle_utc"):
            stamp = datetime.fromisoformat(data[key])
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                raise ValueError(f"{key} has no timezone")
        count = data["consecutive_candle_count"]
        if isinstance(count, bool) or not isinstance(count, int) or count < 50:
            raise ValueError("fewer than 50 consecutive completed candles")
        indicators = data["indicators"]
        for name in ("sma20", "sma50", "rsi14", "return_7d", "return_30d",
                     "volatility_30d_annualized"):
            value = indicators[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"invalid {name}")
        if indicators["sma20"] <= 0 or indicators["sma50"] <= 0:
            raise ValueError("moving averages must be positive")
        if not 0 <= indicators["rsi14"] <= 100 or indicators["volatility_30d_annualized"] < 0:
            raise ValueError("indicator outside its valid range")
        if not isinstance(data["warnings"], list):
            raise ValueError("warnings must be a list")
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        return False, f"Invalid or insufficient market data: {exc}"
    return True, "Valid BTC-EUR market indicators returned."


def main():
    received = []
    responses = []
    original_handle_message = Protocol.handle_message

    def record_message(protocol, message):
        if isinstance(message, dict) and "id" in message:
            method = message.get("method")
            params = message.get("params")
            tool = params.get("name") if isinstance(params, dict) else None
            received.append((method, tool))
            response = original_handle_message(protocol, message)
            if (method, tool) == ("tools/call", "get_bitcoin_indicators"):
                responses.append(response)
            return response
        return original_handle_message(protocol, message)

    started_at = time.monotonic()
    server = None
    thread = None
    started = False
    returncode = None
    stdout = ""
    stderr = ""
    failure = None
    try:
        server = MCPHTTPServer(port=0)
        thread = threading.Thread(target=server.serve_forever)
        with patch.object(Protocol, "handle_message", record_message):
            thread.start()
            started = True
            url = f"http://127.0.0.1:{server.server_address[1]}/mcp"
            prompt = (
                "Use your native MCP client to invoke get_bitcoin_indicators from "
                "the codex_http_test MCP server. Interpret the returned BTC-EUR "
                "indicators and provide a concise market analysis, including relevant "
                "warnings or limitations. Base your analysis only on that tool result. "
                "Do not use shell commands, web search, HTTP clients, or any other "
                "alternative source or method to acquire data. If the tool fails, "
                "report the failure rather than inventing data."
            )
            command = [
                "codex", "exec", "--sandbox", "danger-full-access",
                "--skip-git-repo-check", "--ephemeral", "--color", "never",
                "-c", "mcp_servers.agent-lab.enabled=false",
                "-c", f"mcp_servers.codex_http_test.url={json.dumps(url)}",
                "-c", "features.shell_tool=false",
                "-c", 'web_search="disabled"',
                prompt,
            ]
            try:
                result = subprocess.run(
                    command, input="", capture_output=True, text=True,
                    timeout=120, check=False,
                )
                returncode = result.returncode
                stdout, stderr = result.stdout, result.stderr
            except subprocess.TimeoutExpired as exc:
                stdout = display_output(exc.stdout)
                stderr = display_output(exc.stderr)
                failure = "Codex timed out after 120 seconds."
            except OSError as exc:
                failure = f"Could not launch Codex: {exc}"
    except OSError as exc:
        failure = f"Could not start MCP HTTP server: {exc}"
    finally:
        if started:
            server.shutdown()
            thread.join()
        if server is not None:
            server.server_close()

    duration = time.monotonic() - started_at
    checks = {
        "initialize": ("initialize", None) in received,
        "tools/list": ("tools/list", None) in received,
        "tools/call get_bitcoin_indicators": (
            "tools/call", "get_bitcoin_indicators") in received,
    }
    transport_ok = all(checks.values()) and bool(responses)
    market_ok, market_detail = (validate_market_response(responses[-1])
                                if responses else (False, "No tool response received."))
    if responses and isinstance(responses[-1], dict) and "error" in responses[-1]:
        transport_ok = False
    analysis_ok = bool(stdout.strip())
    print("Codex native Bitcoin MCP integration report")
    for label, passed in checks.items():
        print(f"Server received {label}: {'YES' if passed else 'NO'}")
    print(f"Transport: {'PASS' if transport_ok else 'FAIL'}")
    print(f"Market data: {'PASS' if market_ok else 'FAIL'} ({market_detail})")
    print(f"Codex return code: {returncode if returncode is not None else 'unavailable'}")
    if failure:
        print(f"Failure: {failure}")
    print(f"Market analysis:\n{stdout.strip() or '(none)'}")
    if stderr:
        print(f"Codex diagnostics:\n{stderr}")
    print(f"Execution duration: {duration:.2f} seconds")
    passed = failure is None and returncode == 0 and transport_ok and market_ok and analysis_ok
    print(f"Integration test result: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
