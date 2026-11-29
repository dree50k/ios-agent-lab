"""Manual native Codex MCP-over-HTTP integration test.

Run from the project root after exiting the current Codex session:
    python3 test_codex_mcp_http.py
"""

import json
import subprocess
import threading
from unittest.mock import patch

from mcp_server.http_transport import MCPHTTPServer
from mcp_server.protocol import Protocol


def display_output(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def main():
    received = []
    original_handle_message = Protocol.handle_message

    def record_message(protocol, message):
        # Record only requests that reach the existing protocol dispatcher.
        if isinstance(message, dict) and "id" in message:
            method = message.get("method")
            params = message.get("params")
            tool = params.get("name") if isinstance(params, dict) else None
            received.append((method, tool))
        return original_handle_message(protocol, message)

    server = MCPHTTPServer(port=0)
    thread = threading.Thread(target=server.serve_forever)
    started = False
    returncode = None
    stdout = ""
    stderr = ""
    failure = None
    try:
        with patch.object(Protocol, "handle_message", record_message):
            thread.start()
            started = True
            port = server.server_address[1]
            url = f"http://127.0.0.1:{port}/mcp"
            prompt = (
                "Use your native MCP client to invoke the get_server_info tool "
                "from the codex_http_test MCP server. Report the tool result. "
                "Do not use shell commands, curl, Python, HTTP clients, or any "
                "other substitute for the native MCP tool invocation."
            )
            command = [
                "codex", "exec",
                "--sandbox", "danger-full-access",
                "--skip-git-repo-check",
                "--ephemeral",
                "--color", "never",
                "-c", "mcp_servers.agent-lab.enabled=false",
                "-c", f"mcp_servers.codex_http_test.url={json.dumps(url)}",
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
    finally:
        if started:
            server.shutdown()
            thread.join()
        server.server_close()

    checks = {
        "initialize": ("initialize", None) in received,
        "tools/list": ("tools/list", None) in received,
        "tools/call get_server_info": ("tools/call", "get_server_info") in received,
    }
    print("Codex native MCP HTTP integration report")
    print(f"Endpoint: http://127.0.0.1:{server.server_address[1]}/mcp")
    print(f"Return code: {returncode if returncode is not None else 'unavailable'}")
    if failure:
        print(f"Failure: {failure}")
    for label, passed in checks.items():
        print(f"Server received {label}: {'YES' if passed else 'NO'}")
    print(f"Received requests: {received}")
    print(f"--- stdout ---\n{stdout}")
    print(f"--- stderr ---\n{stderr}")
    passed = failure is None and returncode == 0 and all(checks.values())
    print(f"Result: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
