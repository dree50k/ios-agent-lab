"""Exercise the HTTP server over a real loopback socket."""

import http.client
import json
import threading

from .http_transport import MCPHTTPServer


def main():
    server = MCPHTTPServer()
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                           "clientInfo": {"name": "smoke", "version": "1"}}}
        connection.request("POST", "/mcp", json.dumps(init), headers)
        response = connection.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["result"]["protocolVersion"] == "2025-11-25"
        headers["MCP-Protocol-Version"] = "2025-11-25"
        connection.request("POST", "/mcp",
                           json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}), headers)
        response = connection.getresponse()
        assert response.status == 202 and response.read() == b""
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "get_server_info"}}
        connection.request("POST", "/mcp", json.dumps(call), headers)
        response = connection.getresponse()
        assert response.status == 200
        result = json.loads(response.read())["result"]
        assert json.loads(result["content"][0]["text"])["status"] == "ok"
        connection.close()
        print("HTTP smoke test passed")
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == "__main__":
    main()
