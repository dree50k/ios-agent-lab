"""Fixed tool registration and execution."""

import json
import sys
from pathlib import Path

# The existing project uses sibling imports and has a hyphenated directory name.
_MARKET_DIR = str(Path(__file__).resolve().parent.parent / "bitcoin-intelligence")
if _MARKET_DIR not in sys.path:
    sys.path.insert(0, _MARKET_DIR)

import technical_analysis

SERVER_NAME = "agent-lab-mcp"
SERVER_VERSION = "1.0.0"


class UnknownTool(Exception):
    pass


class InvalidArguments(Exception):
    pass


class ToolRegistry:
    """A registry of explicitly registered, zero-argument tools."""

    def __init__(self):
        self._tools = {}

    def register(self, name, description, handler):
        if not isinstance(name, str) or not name or name in self._tools:
            raise ValueError("Tool name must be nonempty and unique")
        if not callable(handler):
            raise ValueError("Tool handler must be callable")
        self._tools[name] = (description, handler)

    def list_tools(self):
        return [
            {
                "name": name,
                "description": description,
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            }
            for name, (description, _) in self._tools.items()
        ]

    def call(self, name, arguments):
        if name not in self._tools:
            raise UnknownTool(name)
        if not isinstance(arguments, dict) or arguments:
            raise InvalidArguments("This tool accepts no arguments")
        return self._tools[name][1]()


def create_registry():
    registry = ToolRegistry()
    registry.register(
        "get_server_info", "Return server name, version, and status.",
        lambda: {"name": SERVER_NAME, "version": SERVER_VERSION, "status": "ok"},
    )
    registry.register(
        "get_bitcoin_indicators", "Calculate BTC-EUR daily technical indicators.",
        technical_analysis.get_technical_analysis,
    )
    return registry


def tool_result(value, is_error=False):
    result = {"content": [{"type": "text", "text": json.dumps(value, allow_nan=False)}]}
    if is_error:
        result["isError"] = True
    return result
