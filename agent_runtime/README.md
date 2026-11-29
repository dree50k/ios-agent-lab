# Agent runtime

A small, standard-library wrapper around `codex exec`, independent of other projects.
It targets a-Shell on iOS ARM64, Python 3.13, and Codex CLI 0.160.0.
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
current environment and working directory, and Codex can access them.

The runtime uses `danger-full-access`, `--skip-git-repo-check`, `--ephemeral`, and
`--color never`. **danger-full-access is not a security boundary**: the agent can
run commands and access resources available to the current user. Agent instructions
cannot enforce tool restrictions. Only use this runtime with trusted inputs and an
appropriately isolated environment when isolation is needed.

Run mocked unit tests from the project root:

```sh
python3 -m unittest agent_runtime.test_agent_runner
```

For an optional live smoke test, run the following from the project root in a-Shell:

```sh
python3 -m agent_runtime.smoke_test
```

The smoke test starts a real Codex session, may use network access and incur
usage costs, and requires working authentication. It is not run by the unit tests.
