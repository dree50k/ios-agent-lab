# Run from the project root: python3 -m agent_runtime.smoke_test
from . import AgentConfig, AgentRunner


def main():
    config = AgentConfig(
        name="smoke-test",
        instructions="Return an object whose message is exactly Hello from Codex.",
        output_schema={"type": "object", "properties": {"message": {"type": "string"}},
                       "required": ["message"], "additionalProperties": False},
        timeout_seconds=120,
    )
    result = AgentRunner().run(config, {"purpose": "smoke test"})
    if not result.success:
        print(f"Smoke test failed: {result.error} (exit code: {result.return_code})")
        raise SystemExit(1)
    if result.output != {"message": "Hello from Codex."}:
        print(f"Unexpected response: {result.output!r}")
        raise SystemExit(1)
    print(f"Smoke test passed in {result.duration_seconds:.2f}s: {result.output}")


if __name__ == "__main__":
    main()
