"""Exercise the server subprocess over stdio, without requiring network access."""

import json
from pathlib import Path
import subprocess
import sys


def main():
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "smoke-test", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "get_server_info", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
         "params": {"name": "missing"}},
    ]
    project = Path(__file__).resolve().parent.parent
    completed = subprocess.run(
        [sys.executable, "-m", "mcp_server.server"],
        input="".join(json.dumps(message) + "\n" for message in messages),
        text=True, capture_output=True, cwd=project, timeout=20, check=True,
    )
    responses = [json.loads(line) for line in completed.stdout.splitlines()]
    assert [item["id"] for item in responses] == [1, 2, 3, 4, 5]
    assert responses[0]["result"]["protocolVersion"] == "2025-11-25"
    assert responses[1]["result"] == {}
    assert {tool["name"] for tool in responses[2]["result"]["tools"]} == {
        "get_server_info", "get_bitcoin_indicators"}
    assert json.loads(responses[3]["result"]["content"][0]["text"])["status"] == "ok"
    assert responses[4]["error"]["code"] == -32602
    print("MCP stdio smoke test passed.")


if __name__ == "__main__":
    main()
