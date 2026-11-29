# Engineering journey

This document describes the approaches represented in the repository and
their intended progression. The code and tests document experiments, but they
do not preserve a complete history of observed results. Where an outcome is
not supported by recorded evidence, it is identified as unverified.

## Original stdio MCP approach

The initial transport runs a Python MCP server as a subprocess, reading one
JSON-RPC message per line from standard input and writing responses to
standard output. It supports initialization, ping, tool listing, and tool
calls. The server has a subprocess smoke test and unit tests; their existence
alone does not establish results for a particular device.

## iOS process management

The project targets a-Shell on iOS, where process management differs from a
conventional Unix environment. The move to a launcher-owned HTTP server
addresses the practical need to manage the server alongside interactive
Codex. The repository does not establish a general root cause for any
earlier stdio process failure, or prove that stdio cannot work on iOS.

## Diagnostic logging experiments

The stdio server records startup, environment and import details, recognized
MCP methods, response status, termination, and sanitized exception details
to a local debug log. These diagnostics help investigate process lifetime and
protocol traffic without writing it to protocol stdout. They can expose local
paths and should be reviewed before sharing. The repository does not establish
a particular historical failure from these logs.

## Python HTTP loopback experiment

`test_loopback.py` provides a small local HTTP server and client to explore
whether Python can communicate over loopback. Its handler also has a mocked
unit test. The live script must be run to establish the result on a given
device; a mocked handler test alone does not establish network connectivity.

## Codex subprocess loopback experiment

`test_codex_loopback.py` starts a loopback server and asks a real Codex
subprocess to retrieve a temporary response using `curl`. It checks that the
server received the request and that the response matches. This experiment
requires Codex, authentication, network access for inference, and the
necessary local command support. No result for this experiment is recorded
here.

## Streamable HTTP implementation

The project added a loopback-only, stateless HTTP transport at `/mcp`, using
JSON responses for a subset of MCP Streamable HTTP. It uses an OS-assigned
port by default and handles requests sequentially. It does not implement SSE
streams, resumption, or session state, and cannot enforce the initialization
sequence across HTTP requests. Origin checks do not authenticate local
clients. The HTTP unit and smoke tests exercise the implementation, but their
presence does not prove interoperability with every MCP client.

## Native MCP integration

The manual `test_codex_mcp_http.py` experiment configures Codex's native MCP
client for the loopback endpoint and checks for initialization, tool
discovery, and a `get_server_info` call. `test_codex_bitcoin_mcp.py` adds a
live market-indicator call and response checks. Both require a real Codex
session; the latter also requires live market data. No successful live
integration result is asserted here.

## Interactive launcher

`start_agent_lab.py` starts the HTTP server in a thread, checks readiness,
and launches interactive Codex with invocation-local MCP configuration. It
shuts down the server when Codex exits or the launcher is interrupted. Its
unit tests cover launcher behavior with the Codex subprocess mocked; they do
not prove an interactive session works on every device.

## Lessons learned

- Separate transport checks, subprocess checks, and native MCP checks: each
  tests a different boundary.
- Keep protocol output separate from diagnostics, and treat diagnostic files
  as potentially sensitive.
- Loopback reduces network exposure but does not authenticate local callers.
- A minimal MCP implementation needs explicit compatibility limits.
- Local Python infrastructure and local tool execution do not make inference
  local: Codex uses a remote LLM service, and live market data also leaves the
  device.
- Mocked tests provide repeatable coverage; live tests need separate results,
  credentials, connectivity, and awareness of possible usage costs.

During preparation of the initial documentation, 20 selected runtime and
root unit tests, 22 Bitcoin unit tests, and 17 MCP, loopback-handler, and
launcher tests passed. No live Codex integration result or benchmark is
claimed by those observations.
