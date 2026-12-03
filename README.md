# iOS Agent Lab

iOS Agent Lab is an experimental, standard-library Python project for exploring
local agent infrastructure on iOS with a-Shell. It combines a small Model
Context Protocol (MCP) server, an interactive Codex launcher, a reusable agent
runtime, and a Bitcoin market-data example. Version **v0.1.0** is an initial
release of this experiment, not a claim of production readiness.
It is a learning project, not production-ready software or a financial
advisory tool. Do not rely on its output for financial decisions.

> **Security warning:** The launcher requests `danger-full-access`, allowing
> Codex to access and modify resources available to your user, including
> sensitive files and credentials. Untrusted prompts, content, or tool output
> could lead to unintended commands, data loss, or disclosure. The local MCP
> HTTP endpoint has no authentication: other local processes can connect and
> invoke its tools; loopback binding and Origin checks do not authenticate
> clients. Run this experiment only with trusted inputs and in an appropriately
> isolated environment, and review access and approvals carefully.

The launcher, server, protocol handling, and indicator calculations run
locally on iOS. Codex uses remote LLM inference: prompts and relevant context
may be sent to the configured service. The Bitcoin tools also make outbound
requests to Bitvavo. Neither function is an offline, on-device LLM.

## Current capabilities

- Run a minimal MCP server over newline-delimited standard input/output or
  stateless Streamable HTTP on loopback.
- Start the HTTP server and interactive Codex together with a single launcher.
- Fetch public BTC-EUR market data, calculate daily technical indicators, and
  optionally use a Codex-based Market Analyst to interpret them.
- Run Codex with structured input and output through a small Python wrapper.
- Explore the included standalone compound-interest calculator.

The server implements a subset of MCP version `2025-11-25`, not the complete
protocol. The market-data module uses Bitvavo's public API and needs no API key.
See the [server](mcp_server/README.md), [runtime](agent_runtime/README.md),
and [Bitcoin](bitcoin-intelligence/README.md) documentation for details.

## Architecture

```mermaid
flowchart LR
    User --> Launcher["Python interactive launcher"]
    Launcher --> Codex["Codex CLI on iOS"]
    Launcher --> Server["Python MCP server on loopback"]
    Codex <-->|"MCP Streamable HTTP"| Server
    Codex <-->|"remote inference"| LLM["LLM service"]
    Server --> Analysis["BTC-EUR indicators"]
    Analysis -->|"HTTPS"| Bitvavo["Bitvavo public API"]
    Runtime["Python agent runtime"] -->|"subprocess"| Codex
```

The stdio server is also available separately. The Market Analyst workflow
calls the runtime directly; the MCP server does not invoke the Market Analyst.
See the [engineering journey](docs/engineering-journey.md) for the evolution
and evidence behind these components.

## Prerequisites and installation

- a-Shell on iOS with Python 3.13; other environments and versions have not
  been established as supported.
- A working, authenticated Codex CLI supporting the launcher options. The
  runtime documentation identifies Codex CLI 0.160.0 as its target.
- Network access for remote inference and live market data.

Obtain a copy of the repository in a-Shell and change into its root directory.
No third-party Python packages are required by the current code. Install and
authenticate Codex separately using the instructions for your environment; the
project does not store credentials. a-Shell provides `lg2` for Git operations.

## Interactive launcher

From the project root, in a terminal outside an existing Codex session:

```sh
python3 start_agent_lab.py
```

The launcher starts the MCP HTTP server on an OS-assigned loopback port,
checks that it responds, and starts interactive Codex with inherited terminal
input and output. It disables the `agent-lab` stdio registration and registers
the HTTP endpoint through command-line overrides for this invocation only;
it does not change persistent Codex configuration. Exiting Codex or pressing
Ctrl-C stops the server. The launcher requests `danger-full-access` and
`on-request` approval, and disables the daemon and alternate screen.

For the standalone market-report workflow, run
`python3 bitcoin-intelligence/run_analysis.py` from the project root. It saves
a generated JSON report in `bitcoin-intelligence/`; see the
[Bitcoin documentation](bitcoin-intelligence/README.md) for its data and
validation limits.

## Available MCP tools

Both tools accept an empty argument object and return JSON encoded as text.

| Tool | Purpose |
| --- | --- |
| `get_server_info` | Return the server name, version, and status. |
| `get_bitcoin_indicators` | Fetch BTC-EUR daily candles and calculate indicators, including data-quality warnings. Network or analysis failures are returned as tool errors. |

## Testing

From the project root, run these unit suites sequentially:

```sh
python3 -m unittest test_compound_interest test_codex_bitcoin_mcp_unit agent_runtime.test_agent_runner
python3 -m unittest discover -s bitcoin-intelligence
python3 -m unittest mcp_server.test_server mcp_server.test_http_transport test_loopback test_start_agent_lab
```

These include mocked tests and local HTTP tests. In the documentation
preparation session, the corresponding suites passed: 20, 22, and 17 tests,
respectively. These results do not establish that live integrations pass or
that the suites pass in another environment.

Optional local transport smoke tests:

```sh
python3 -m mcp_server.smoke_test
python3 -m mcp_server.http_smoke_test
python3 test_loopback.py
```

The following are optional live integration experiments. Run them outside an
existing Codex session; they require a working authenticated Codex CLI and
may use network access and incur usage costs. The loopback experiment also
asks Codex to use `curl`. The Bitcoin integration additionally needs access to
Bitvavo. Their presence does not establish a successful result for your setup.

```sh
python3 -m unittest test_codex_loopback
python3 test_codex_mcp_http.py
python3 test_codex_bitcoin_mcp.py
python3 -m agent_runtime.smoke_test
```

## Limitations and security

- HTTP binds to loopback, but has no authentication. Other local processes can
  connect; Origin checks are not authentication. It is stateless, processes
  requests sequentially, and does not implement SSE streams or resumption.
  See the [server documentation](mcp_server/README.md) for protocol limits.
- `danger-full-access` is not a security boundary. Codex can access resources
  available to the user, and prompt instructions cannot enforce tool
  restrictions. Use trusted inputs and an appropriately isolated environment.
- The stdio server writes diagnostic logs that can contain local paths and
  runtime details. Generated logs and reports are ignored by Git, but review
  files and credentials before sharing.
- Market data can be delayed, incomplete, or unavailable. Indicators and
  model interpretations can be wrong and are not trade instructions. The
  runtime parses JSON but does not independently validate its output against
  the supplied schema; the Market Analyst performs its own field validation.
- Behavior across iOS versions, a-Shell releases, Codex versions, and other MCP
  clients has not been comprehensively tested.

## License

This project is licensed under the [MIT License](LICENSE).
