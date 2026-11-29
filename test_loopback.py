"""Check local HTTP communication; run with --test to run the unit tests."""

import io
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import Mock
from urllib.request import urlopen


RESPONSE_BODY = b"Hello from the loopback server!\n"


class LoopbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(RESPONSE_BODY)))
        self.end_headers()
        self.wfile.write(RESPONSE_BODY)

    def log_message(self, format, *args):
        pass


def main():
    with HTTPServer(("127.0.0.1", 0), LoopbackHandler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            port = server.server_address[1]
            with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
                print(f"HTTP status: {response.status}")
                print(f"Response body: {response.read().decode('utf-8')}")
        finally:
            server.shutdown()
            thread.join()


class LoopbackHandlerTests(unittest.TestCase):
    def test_get_returns_expected_response(self):
        handler = object.__new__(LoopbackHandler)
        handler.send_response = Mock()
        handler.send_header = Mock()
        handler.end_headers = Mock()
        handler.wfile = io.BytesIO()

        handler.do_GET()

        handler.send_response.assert_called_once_with(200)
        handler.send_header.assert_any_call("Content-Length", str(len(RESPONSE_BODY)))
        handler.end_headers.assert_called_once_with()
        self.assertEqual(handler.wfile.getvalue(), RESPONSE_BODY)


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        main()
