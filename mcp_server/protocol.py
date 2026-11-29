"""Minimal sequential JSON-RPC and MCP request handling."""

import json
import logging

from .tool_registry import (SERVER_NAME, SERVER_VERSION, InvalidArguments,
                            UnknownTool, create_registry, tool_result)

PROTOCOL_VERSION = "2025-11-25"


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def _invalid_constant(value):
    raise ValueError("Invalid JSON constant")


class Protocol:
    def __init__(self, registry=None):
        self.registry = registry if registry is not None else create_registry()
        self.state = "new"

    def handle_line(self, line):
        try:
            message = json.loads(line, parse_constant=_invalid_constant)
        except (ValueError, RecursionError):
            return error(None, -32700, "Parse error")
        return self.handle_message(message)

    def handle_message(self, message):
        if not isinstance(message, dict):
            return error(None, -32600, "Invalid Request")
        has_id = "id" in message
        request_id = message.get("id")
        valid_id = (request_id is None or isinstance(request_id, str)
                    or (isinstance(request_id, int) and not isinstance(request_id, bool)))
        valid = (message.get("jsonrpc") == "2.0"
                 and isinstance(message.get("method"), str)
                 and valid_id)
        if not valid:
            # A malformed object is not necessarily a notification.
            return error(None, -32600, "Invalid Request")
        method = message["method"]
        params = message.get("params", {})
        if not has_id:
            if method == "notifications/initialized" and self.state == "initializing" and isinstance(params, dict):
                self.state = "ready"
            return None
        if not isinstance(params, dict):
            return error(request_id, -32602, "Invalid params")
        try:
            result = self._dispatch(method, params)
        except ProtocolError as exc:
            return error(request_id, exc.code, exc.message)
        except Exception:
            logging.exception("Unexpected request failure")
            return error(request_id, -32603, "Internal error")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def _dispatch(self, method, params):
        if method == "ping":
            return {}
        if method == "initialize":
            client = params.get("clientInfo")
            if (self.state != "new" or not isinstance(params.get("protocolVersion"), str)
                    or not params["protocolVersion"]
                    or not isinstance(params.get("capabilities"), dict)
                    or not isinstance(client, dict)
                    or not isinstance(client.get("name"), str) or not client["name"]
                    or not isinstance(client.get("version"), str) or not client["version"]):
                raise ProtocolError(-32602, "Invalid initialization parameters or state")
            self.state = "initializing"
            return {"protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}}
        if self.state != "ready":
            raise ProtocolError(-32002, "Server not initialized")
        if method == "tools/list":
            if "cursor" in params:
                raise ProtocolError(-32602, "Pagination is not supported")
            return {"tools": self.registry.list_tools()}
        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments", {})
            if not isinstance(name, str) or not name or not isinstance(arguments, dict):
                raise ProtocolError(-32602, "Invalid tool name or arguments")
            try:
                value = self.registry.call(name, arguments)
            except UnknownTool:
                raise ProtocolError(-32602, "Unknown tool")
            except InvalidArguments as exc:
                raise ProtocolError(-32602, str(exc))
            except Exception:
                logging.exception("Tool execution failed")
                return tool_result({"error": "Tool execution failed"}, is_error=True)
            return tool_result(value)
        raise ProtocolError(-32601, "Method not found")


class ProtocolError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
