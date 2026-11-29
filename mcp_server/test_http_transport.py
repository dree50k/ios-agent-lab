import http.client
import json
import threading
import unittest

from mcp_server.http_transport import MCPHTTPServer


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = MCPHTTPServer()
        cls.thread = threading.Thread(target=cls.server.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def send(self, method="POST", message=None, headers=None, path="/mcp", raw=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        base = {"Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "MCP-Protocol-Version": "2025-11-25"}
        if headers:
            base.update(headers)
        body = raw if raw is not None else json.dumps(message).encode()
        connection.request(method, path, body if method == "POST" else None, base)
        response = connection.getresponse()
        result = (response.status, response.read(), dict(response.getheaders()))
        connection.close()
        return result

    def test_initialize_and_tools(self):
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "1"}}}
        status, body, headers = self.send(message=init)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertNotIn("MCP-Session-Id", headers)
        status, body, _ = self.send(message={"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual((status, body), (202, b""))
        status, body, _ = self.send(message={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["result"]["tools"]), 2)

    def test_security_and_negotiation(self):
        msg = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        self.assertEqual(self.send(message=msg, headers={"Origin": "https://evil.example"})[0], 403)
        origin = f"http://localhost:{self.server.server_port}"
        self.assertEqual(self.send(message=msg, headers={"Origin": origin})[0], 200)
        self.assertEqual(self.send(message=msg, headers={"MCP-Protocol-Version": "bad"})[0], 400)
        self.assertEqual(self.send(message=msg, headers={"MCP-Protocol-Version": ""})[0], 400)
        self.assertEqual(self.send(message=msg, headers={"Accept": "application/json"})[0], 406)
        self.assertEqual(self.send(message=msg, headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.send(message=msg, path="/other")[0], 404)
        self.assertEqual(self.send(method="GET")[0], 405)
        self.assertEqual(self.send(method="DELETE")[0], 405)

    def test_invalid_messages(self):
        self.assertEqual(self.send(raw=b"{")[0], 400)
        self.assertEqual(self.send(message=[])[0], 400)
        self.assertEqual(self.send(message={"jsonrpc": "2.0", "id": 1, "result": {}})[0], 400)
        self.assertEqual(self.send(message={"jsonrpc": "2.0", "method": 1})[0], 400)
        status, body, _ = self.send(message={"jsonrpc": "2.0", "id": 1, "method": "unknown"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
