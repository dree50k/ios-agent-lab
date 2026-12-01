# Agent runtime

A small, standard-library wrapper around `codex exec`, independent of other projects.
It targets Debian ARM64 and a-Shell on iOS ARM64.
Codex must be installed and authenticated separately.

```python
from agent_runtime import AgentConfig, AgentRunner

config = AgentConfig(
    name="example",
    instructions="Summarize the input in the summary field.",
    output_schema={"type": "object", "properties": {"summary": {"type": "string"}},
                   "required": ["summary"], "additionalProperties": False},
    timeout_seconds=120,
)
result = AgentRunner().run(config, {"text": "Example input"})
if result.success:
    print(result.output)
else:
    print(result.error, result.return_code)
```

Input and schema must be JSON serializable. The schema is passed to Codex; this
wrapper parses the resulting JSON but does not independently validate it against
the schema. A JSON `null` response is valid; use `success` to distinguish it from
a failure. Errors omit subprocess output to avoid exposing secrets. The runner
does not retry or execute commands from the response. The subprocess inherits the
current environment.

On Debian, Codex runs from the per-call temporary directory with a read-only
shell sandbox and approval policy `never`. It skips user config and exec-policy
rules, registers no MCP servers, and disables web search and apps. Use Codex
authentication that works without user config overrides. The CLI itself reads
the schema and writes the response. The sandbox policy applies to agent shell
commands, and read-only access can still expose readable files.

On a-Shell, the subprocess keeps the caller's working directory and uses
`danger-full-access`. The agent can run commands and access resources available
to the current user. Agent instructions cannot enforce tool restrictions.

Run mocked unit tests from the project root:

```sh
python3 -m unittest agent_runtime.test_agent_runner agent_runtime.test_codex_executable
```

For an optional live smoke test, run the following from the project root in a-Shell:

```sh
python3 -m agent_runtime.smoke_test
```

The smoke test starts a real Codex session, may use network access and incur
usage costs, and requires working authentication. It is not run by the unit tests.
