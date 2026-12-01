import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from mcp_server.protocol import Protocol
from mcp_server.server import serve
from mcp_server.tool_registry import ToolRegistry


def request(method, params=None, request_id=1):
    return {"jsonrpc": "2.0", "id": request_id, "method": method,
            "params": {} if params is None else params}


def initialize(protocol, version="2025-11-25"):
    return protocol.handle_message(request("initialize", {
        "protocolVersion": version, "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    }))


def ready(protocol):
    initialize(protocol)
    protocol.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"})


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.protocol = Protocol()

    def test_initialization_and_version_negotiation(self):
        result = initialize(self.protocol, "unsupported")["result"]
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(self.protocol.handle_message(request("tools/list"))["error"]["code"], -32002)
        self.assertEqual(self.protocol.handle_message(request("ping"))["result"], {})

    def test_discovery_and_server_info(self):
        ready(self.protocol)
        tools = self.protocol.handle_message(request("tools/list"))["result"]["tools"]
        self.assertEqual({tool["name"] for tool in tools},
                         {"get_server_info", "get_bitcoin_indicators"})
        result = self.protocol.handle_message(request("tools/call", {"name": "get_server_info"}))
        self.assertEqual(json.loads(result["result"]["content"][0]["text"])["status"], "ok")

    def test_bitcoin_uses_mocked_market_data(self):
        from mcp_server import tool_registry
        with patch.object(tool_registry.technical_analysis.market_data, "get_daily_candles",
                          return_value={"market": "BTC-EUR", "interval": "1d", "candles": []}) as fetch:
            ready(self.protocol)
            result = self.protocol.handle_message(request("tools/call", {"name": "get_bitcoin_indicators"}))
        data = json.loads(result["result"]["content"][0]["text"])
        self.assertEqual(data["market"], "BTC-EUR")
        self.assertIn("rsi14", data["indicators"])
        fetch.assert_called_once()

    def test_tool_failure_is_tool_error(self):
        registry = ToolRegistry()
        def fail():
            raise KeyError("internal")
        registry.register("fail", "test", fail)
        protocol = Protocol(registry)
        ready(protocol)
        with self.assertLogs(level="ERROR"):
            result = protocol.handle_message(request("tools/call", {"name": "fail"}))
        self.assertTrue(result["result"]["isError"])

    def test_invalid_requests(self):
        self.assertEqual(self.protocol.handle_line("{")["error"]["code"], -32700)
        self.assertEqual(self.protocol.handle_line("NaN")["error"]["code"], -32700)
        self.assertEqual(self.protocol.handle_message([])["error"]["code"], -32600)
        self.assertEqual(self.protocol.handle_message({"jsonrpc": "2.0", "id": True, "method": "ping"})["error"]["code"], -32600)
        self.assertEqual(self.protocol.handle_message(request("initialize", {}))["error"]["code"], -32602)

    def test_unknown_methods_tools_and_invalid_arguments(self):
        ready(self.protocol)
        self.assertEqual(self.protocol.handle_message(request("unknown"))["error"]["code"], -32601)
        self.assertEqual(self.protocol.handle_message(request("tools/call", {"name": "missing"}))["error"]["code"], -32602)
        self.assertEqual(self.protocol.handle_message(request("tools/call", {"name": "get_server_info", "arguments": {"x": 1}}))["error"]["code"], -32602)
        self.assertEqual(self.protocol.handle_message(request("tools/call", {"name": "get_server_info", "arguments": []}))["error"]["code"], -32602)

    def test_notifications_do_not_reply(self):
        ready(self.protocol)
        for method in ("ping", "unknown", "tools/call", "notifications/initialized"):
            self.assertIsNone(self.protocol.handle_message({"jsonrpc": "2.0", "method": method, "params": []}))

    def test_stdio_eof_and_output(self):
        input_stream = io.StringIO('{"jsonrpc":"2.0","method":"ping"}\n{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        output = io.StringIO()
        serve(input_stream, output)
        self.assertEqual(json.loads(output.getvalue()), {"jsonrpc": "2.0", "id": 1, "result": {}})

    def test_stdio_process_exits_after_client_closes_stdin(self):
        project = Path(__file__).resolve().parent.parent
        completed = subprocess.run(
            [sys.executable, "-B", "-m", "mcp_server.server"],
            cwd=project, input=json.dumps(request("ping")) + "\n",
            text=True, capture_output=True, timeout=5, check=True,
        )
        self.assertEqual(json.loads(completed.stdout), {
            "jsonrpc": "2.0", "id": 1, "result": {},
        })

    def test_shutdown_is_not_a_protocol_method(self):
        ready(self.protocol)
        self.assertEqual(self.protocol.handle_message(request("shutdown"))["error"]["code"], -32601)
        self.assertEqual(self.protocol.handle_message(request("ping"))["result"], {})

    def test_diagnostics_do_not_include_request_data(self):
        lines = [
            request("initialize", {"protocolVersion": "2025-11-25",
                                   "secret": "credential-value"}),
            request("credential-value"),
        ]
        input_stream = io.StringIO("".join(json.dumps(line) + "\n" for line in lines))
        output = io.StringIO()
        with patch("mcp_server.server._diagnostic") as diagnostic:
            serve(input_stream, output)
        messages = [call.args[0] for call in diagnostic.call_args_list]
        self.assertIn("Incoming MCP method: initialize", messages)
        self.assertIn("Requested protocol version: 2025-11-25", messages)
        self.assertIn("Outgoing response status: error", messages)
        self.assertIn("stdin EOF", messages)
        self.assertNotIn("credential-value", " ".join(messages))

    def test_diagnostic_exception_omits_exception_message(self):
        from mcp_server.server import _exception
        try:
            raise ValueError("credential-value")
        except ValueError:
            import sys
            with patch("mcp_server.server._diagnostic") as diagnostic:
                _exception(sys.exc_info())
        messages = [call.args[0] for call in diagnostic.call_args_list]
        self.assertIn("Exception: ValueError", messages)
        self.assertTrue(any(message.startswith("Traceback: ") for message in messages))
        self.assertNotIn("credential-value", " ".join(messages))


if __name__ == "__main__":
    unittest.main()
