"""Launch interactive Codex with the Agent Lab MCP server."""

import http.client
import json
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from mcp_server.http_transport import MCPHTTPServer
from agent_runtime.codex_executable import find_codex
from agent_runtime.platform_support import is_debian as use_stdio


PROJECT_ROOT = Path(__file__).resolve().parent


def wait_until_ready(port, thread, timeout=5.0):
    """Wait until the MCP HTTP handler responds, or raise an error."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not thread.is_alive():
            raise RuntimeError("MCP server stopped before becoming ready")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
        try:
            connection.request("GET", "/mcp")
            response = connection.getresponse()
            response.read()
            if response.status == 405:
                return
        except OSError:
            pass
        finally:
            connection.close()
        time.sleep(0.05)
    raise TimeoutError("MCP server did not become ready")


def codex_command(url, executable="codex"):
    """Build invocation-local configuration for interactive Codex."""
    return [
        executable,
        "--no-daemon",
        "--no-alt-screen",
        "--sandbox", "danger-full-access",
        "--ask-for-approval", "on-request",
        "-c", "mcp_servers.agent-lab.enabled=false",
        "-c", f"mcp_servers.agent_lab_http.url={json.dumps(url)}",
    ]


def stdio_command(executable):
    registration = (
        "command = " + json.dumps(sys.executable)
        + ', args = ["-B", "-m", "mcp_server.server"], cwd = '
        + json.dumps(str(PROJECT_ROOT))
    )
    return [
        executable, "--no-daemon", "--no-alt-screen",
        "--sandbox", "read-only", "--ask-for-approval", "never",
        "--cd", str(PROJECT_ROOT),
        "-c", f"mcp_servers.agent-lab={{ {registration} }}",
        "-c", 'mcp_servers.agent-lab.tools.get_server_info.approval_mode="approve"',
        "-c", 'mcp_servers.agent-lab.tools.get_bitcoin_indicators.approval_mode="approve"',
        "-c", f"mcp_servers.agent_lab_http={{ enabled = false, {registration} }}",
    ]


def run_http(executable):
    server = None
    thread = None
    started = False
    try:
        server = MCPHTTPServer(port=0)
        thread = threading.Thread(target=server.serve_forever, name="agent-lab-mcp")
        thread.start()
        started = True
        port = server.server_address[1]
        wait_until_ready(port, thread)
        url = f"http://127.0.0.1:{port}/mcp"
        print(f"Agent Lab MCP ready at {url}", flush=True)
        print("Starting interactive Codex.", flush=True)
        return subprocess.run(codex_command(url, executable), check=False).returncode
    finally:
        if server is not None:
            if started:
                if thread.is_alive():
                    server.shutdown()
                thread.join()
            server.server_close()
            print("Agent Lab MCP server stopped.", flush=True)


def main():
    try:
        executable = find_codex()
        if not use_stdio():
            return run_http(executable)
        print("Starting interactive Codex with stdio MCP.", flush=True)
        status = subprocess.run(
            stdio_command(executable), cwd=PROJECT_ROOT, check=False,
        ).returncode
        return 130 if status == -signal.SIGINT else status
    except KeyboardInterrupt:
        print("\nAgent Lab interrupted.", file=sys.stderr, flush=True)
        return 130
    except Exception as exc:
        print(f"Agent Lab error: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
