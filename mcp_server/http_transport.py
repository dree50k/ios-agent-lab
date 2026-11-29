"""Stateless, loopback-only MCP Streamable HTTP transport."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

from .protocol import PROTOCOL_VERSION, Protocol
from .tool_registry import create_registry

MAX_BODY = 1024 * 1024


def accepts(header, media_type):
    """Check whether an Accept header permits a specific response type."""
    for item in header.split(","):
        parts = item.strip().split(";")
        if parts[0].strip().lower() not in (media_type, "*/*"):
            continue
        try:
            quality = next((float(p.split("=", 1)[1]) for p in parts[1:]
                            if p.strip().lower().startswith("q=")), 1.0)
        except ValueError:
            continue
        if 0 < quality <= 1:
            return True
    return False


class MCPHTTPServer(HTTPServer):
    def __init__(self, port=0, registry=None):
        self.registry = registry if registry is not None else create_registry()
        super().__init__(("127.0.0.1", port), MCPHandler)


class MCPHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def reply(self, status, body=b"", content_type=None, extra=None):
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if body:
            self.wfile.write(body)
        self.close_connection = True

    def check_common(self):
        origins = self.headers.get_all("Origin", [])
        allowed = {f"http://127.0.0.1:{self.server.server_port}",
                   f"http://localhost:{self.server.server_port}"}
        if origins and (len(origins) != 1 or origins[0] not in allowed):
            self.reply(403)
            return False
        if self.path != "/mcp":
            self.reply(404)
            return False
        versions = self.headers.get_all("MCP-Protocol-Version", [])
        if len(versions) > 1 or (versions and versions[0] != PROTOCOL_VERSION):
            self.reply(400)
            return False
        return True

    def do_GET(self):
        if self.check_common():
            self.reply(405, extra={"Allow": "POST, GET"})

    def do_DELETE(self):
        if self.check_common():
            self.reply(405, extra={"Allow": "POST, GET"})

    def do_POST(self):
        if not self.check_common():
            return
        accept = ",".join(self.headers.get_all("Accept", []))
        if not (accepts(accept, "application/json") and
                accepts(accept, "text/event-stream")):
            self.reply(406)
            return
        content_types = self.headers.get_all("Content-Type", [])
        if (len(content_types) != 1 or
                content_types[0].split(";", 1)[0].strip().lower() != "application/json"):
            self.reply(415)
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit()):
            self.reply(400)
            return
        length = int(lengths[0])
        if length > MAX_BODY:
            self.reply(413)
            return
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                self.reply(400)
                return
            message = json.loads(raw.decode("utf-8"),
                                 parse_constant=lambda value: (_ for _ in ()).throw(ValueError()))
        except (UnicodeDecodeError, ValueError, RecursionError):
            self.reply(400)
            return
        if not isinstance(message, dict):
            self.reply(400)
            return
        if message.get("method") != "initialize" and not self.headers.get("MCP-Protocol-Version"):
            self.reply(400)
            return
        # This server never issues requests, so it cannot accept client responses.
        if "method" not in message:
            self.reply(400)
            return
        protocol = Protocol(self.server.registry)
        if message.get("method") != "initialize":
            protocol.state = "ready"
        response = protocol.handle_message(message)
        if response is None:
            self.reply(202)
            return
        if "id" not in message:
            self.reply(400)
            return
        body = json.dumps(response, ensure_ascii=True, allow_nan=False).encode("utf-8")
        self.reply(200, body, "application/json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    with MCPHTTPServer(args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/mcp", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
