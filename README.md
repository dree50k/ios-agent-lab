# iOS Agent Lab

iOS Agent Lab is an experimental, standard-library Python project for exploring
local agent infrastructure on iOS with a-Shell and on Debian ARM64. It combines a small Model
Context Protocol (MCP) server, an interactive Codex launcher, a reusable agent
runtime, and a Bitcoin market-data example. Version **v0.1.0** is an initial
release of this experiment, not a claim of production readiness.
It is a learning project, not production-ready software or a financial
advisory tool. Do not rely on its output for financial decisions.

> **Security warning:** Debian uses a read-only shell sandbox and no approval
> escalation; readable files may still be exposed, and shell sandboxing does
> not control all tool access. On a-Shell and other non-Debian environments,
> the fallback requests `danger-full-access`. The loopback HTTP endpoint has
> no client authentication. Use trusted inputs in an isolated environment.

The launcher, server, protocol handling, and indicator calculations run
locally on either platform. Codex uses remote LLM inference: prompts and relevant context
may be sent to the configured service. The Bitcoin tools also make outbound
requests to Bitvavo. Neither function is an offline, on-device LLM.

## Choose your platform

The project maintains two separate development lines in the same repository.

| Platform | Branch | Launcher transport |
| --- | --- | --- |
| iPhone / a-Shell | [`master`](https://github.com/dree50k/ios-agent-lab/tree/master) | Loopback HTTP |
| Raspberry Pi / Debian ARM64 | [`feature/debian-arm64-migration`](https://github.com/dree50k/ios-agent-lab/tree/feature/debian-arm64-migration) | Native stdio |

The Debian branch also preserves an a-Shell fallback; the `master` branch is
the original iOS implementation. The `archive/merged-master` branch is retained
for historical reference only; it is not a supported development target. The
two active branches are maintained independently, not merged by default.

## Current capabilities

- Run a minimal MCP server over newline-delimited standard input/output or
  stateless Streamable HTTP on loopback.
- Start interactive Codex with stdio MCP on Debian or loopback HTTP on a-Shell.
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
    Launcher --> Codex["Codex CLI"]
    Launcher -->|"a-Shell"| Server["Python MCP server"]
    Codex <-->|"stdio on Debian / loopback HTTP on a-Shell"| Server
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

- Debian 12 ARM64 with Python 3.11, or a-Shell on iOS with Python 3.13.
- A working, authenticated Codex CLI supporting the launcher options. The
  Debian standalone integration was verified with Codex CLI 0.172.0. The
  original a-Shell target is Codex CLI 0.160.0.
- Network access for remote inference and live market data.

Clone the Debian branch, then enter the project:

```sh
git clone --branch feature/debian-arm64-migration https://github.com/dree50k/ios-agent-lab.git ios-agent-lab
cd ios-agent-lab
```

This URL uses anonymous HTTPS access once the repository is public; before
publication use an authenticated Git connection.
No third-party Python packages are required by the current code. Install and
authenticate Codex separately using the instructions for your environment; the
project does not store credentials. a-Shell provides `lg2` for Git operations.
Set `CODEX_EXECUTABLE` to an absolute executable path if Codex is unavailable
through `PATH` or the supported launcher fallbacks.

## Interactive launcher

From the project root, in a terminal outside an existing Codex session:

```sh
python3 start_agent_lab.py
```

On Debian and Debian derivatives, Codex starts the Python stdio server from the
project directory. The launcher uses a read-only shell sandbox, disables shell
approval escalation, and preapproves only `get_server_info` and
`get_bitcoin_indicators` for the Agent Lab MCP server.

On a-Shell, the launcher starts the MCP HTTP server on an OS-assigned loopback
port, checks readiness, and registers the endpoint for the invocation. This
path uses the existing `danger-full-access` and `on-request` settings.
Both launch paths inherit the terminal and disable the daemon and alternate
screen. MCP registration overrides apply to the invocation.

The stdio server exits when its client closes stdin. The HTTP launcher shuts
down its server and closes the socket when Codex exits or the launcher handles
Ctrl-C. See the [MCP shutdown notes](mcp_server/README.md#shutdown).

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
python3 -m unittest test_compound_interest test_codex_bitcoin_mcp_unit agent_runtime.test_agent_runner agent_runtime.test_codex_executable
python3 -m unittest discover -s bitcoin-intelligence
python3 -m unittest mcp_server.test_server mcp_server.test_http_transport test_loopback test_start_agent_lab
```

These suites make no external requests. The HTTP tests need permission to
bind and connect to localhost in restricted environments.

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

To exercise the standalone Market Analyst with synthetic input and one real
Codex inference request, run from the project root:

```sh
python3 -B -c 'import sys; sys.path.insert(0, "bitcoin-intelligence"); from market_analyst import analyze; from technical_analysis import analyze_candles; print(analyze(analyze_candles({"market": "BTC-EUR", "interval": "1d", "candles": []})))'
```

This validates the structured report without fetching Bitvavo data or saving a
market report.

## Verification record

The following results were observed on 19 December 2026 after restoring the
original branch history. The runs used the real device environments, not a CI
simulation.

| Platform | Test discovery | Bitcoin suite | Total passed | Live MCP smoke test |
| --- | ---: | ---: | ---: | --- |
| iPhone / a-Shell (`634f245`) | 38 | 22 | 60 | Passed (HTTP) |
| Raspberry Pi / Debian ARM64 (`2b3bbf1`) | 53 | 22 | 75 | Passed (stdio) |

On each device, `python3 -m unittest discover -v` and
`python3 -m unittest discover -s bitcoin-intelligence -v` completed
successfully. **Full discovery includes a live Codex loopback test**; it is
not an offline-only suite. Use the explicitly listed unit suites above for
local/offline testing. The interactive launcher was also started separately
and `get_server_info` returned the expected server name, version and status
on both devices. These are historical observations for the indicated
commits, not a guarantee of compatibility with other versions or evidence of
a comprehensive security audit.

## Limitations and security

- HTTP binds to loopback, but has no authentication. Other local processes can
  connect; Origin checks are not authentication. It is stateless, processes
  requests sequentially, and does not implement SSE streams or resumption.
  See the [server documentation](mcp_server/README.md) for protocol limits.
- Debian AgentRunner runs in a temporary working directory with a read-only
  shell sandbox and no approval escalation. The Codex CLI writes the structured
  response file itself. On a-Shell, `danger-full-access` gives Codex access to
  resources available to the user. Prompt instructions cannot enforce tool
  restrictions.
- The stdio server writes diagnostic logs that can contain local paths and
  runtime details. Generated logs and reports are ignored by Git, but review
  files and credentials before sharing.
- Market data can be delayed, incomplete, or unavailable. Indicators and
  model interpretations can be wrong and are not trade instructions. The
  runtime parses JSON but does not independently validate its output against
  the supplied schema; the Market Analyst performs its own field validation.
- Behavior across iOS versions, a-Shell releases, Codex versions, and other MCP
  clients has not been comprehensively tested.

See [SECURITY.md](SECURITY.md) for safe-use guidance and vulnerability reporting.

## License

This project is licensed under the [MIT License](LICENSE).
