# Educational MCP server

This is a minimal, standard-library implementation of a subset of MCP
2025-11-25, not a full MCP implementation. From the repository root:

```sh
python3 -m mcp_server.server
python3 -m unittest mcp_server.test_server
python3 -m mcp_server.smoke_test
python3 -m mcp_server.http_transport --port 0
python3 -m unittest mcp_server.test_http_transport
python3 -m mcp_server.http_smoke_test
```

The server reads one JSON-RPC message per line on stdin, writes responses on
stdout, logs errors to stderr, and exits when stdin closes. Requests run
sequentially. Start with an `initialize` request containing `protocolVersion`,
`capabilities`, and `clientInfo` (`name` and `version`); then send the
`notifications/initialized` notification before calling tools. The server
supports only version `2025-11-25`: when a client proposes another version it
returns its supported version, leaving the client to decide whether to continue.

Supported methods are `initialize`, `ping`, `tools/list`, and `tools/call`.
The fixed tools `get_server_info` and `get_bitcoin_indicators` accept empty
arguments only. Tool results contain JSON encoded as text. The Bitcoin tool
uses the existing Bitvavo market data and technical analysis modules; it
makes an outgoing HTTPS request and can return a tool error when data cannot
be fetched or analyzed. Indicators use completed daily candles and include
the existing analysis warnings and timestamps. The server does not invoke the
Market Analyst Agent.

The HTTP command prints its loopback URL; port 0 (the default) asks the OS
to choose a port. Press Ctrl-C to stop it. It exposes `/mcp` only and
accepts JSON POSTs with both `application/json` and `text/event-stream` in
`Accept`. Responses use JSON, and accepted notifications return HTTP 202.
Origins, when present, must be exactly `http://127.0.0.1:<port>` or
`http://localhost:<port>`. This is not authentication; local processes can
connect without an Origin. The supported protocol version header is
`2025-11-25`, required on POSTs after initialization. Older clients which
omit it on later requests are not supported.

HTTP is stateless: it issues no session IDs and cannot enforce the
initialize/initialized sequence across requests. Clients must still follow
that sequence. SSE streams and resumption are not implemented (GET returns
405); client responses are rejected because the server sends no requests.
HTTP DELETE returns 405, and requests are handled sequentially. Bodies are
limited to 1 MiB and chunked request bodies are unsupported.

The implementation does not support batch messages, resources,
prompts, subscriptions, pagination, task execution, cancellation, server
requests, or dynamic tool-list notifications. It does not expose a network
endpoint other than the optional loopback HTTP endpoint. Unknown tools and invalid arguments produce JSON-RPC invalid-params
errors; runtime tool failures produce MCP tool results with `isError: true`.
The unit tests mock market data; the subprocess smoke test exercises the
protocol and server-info tool without calling the live market API.

## Shutdown

Codex owns the stdio child on Debian. Closing the child's stdin lets the
Python read loop reach EOF and return normally. There is no JSON-RPC
`shutdown` method. Requests run synchronously, so the server reaches
EOF after any in-flight call finishes.

For diagnosis, compare the `stdin EOF` and `Process termination` entries
in `mcp_server/mcp_debug.log`. Direct subprocess verification produced both
entries and exit status 0. An existing log pair recorded about 1.5 seconds
between the two entries. That measures time inside the child after EOF,
and the log alone cannot identify the cause or show how long Codex took to
close stdin. Signal termination may leave no final log entry. The subprocess
test verifies the EOF path independently of Codex's interactive exit timing.

For the launcher-managed HTTP transport, the Python launcher calls
`shutdown()`, joins the serving thread, and closes the listening socket
when the Codex process exits. The server handles requests sequentially, so
an active request can delay cleanup. The loopback tests exercise cleanup on
normal exit, a launcher-handled interrupt, and readiness failure.
