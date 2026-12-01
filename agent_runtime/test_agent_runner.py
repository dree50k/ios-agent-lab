import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_runtime import AgentConfig, AgentRunner


class AgentRunnerTests(unittest.TestCase):
    def setUp(self):
        executable = patch("agent_runtime.agent_runner.find_codex", return_value="/tools/codex")
        executable.start()
        self.addCleanup(executable.stop)
        debian = patch("agent_runtime.agent_runner.is_debian", return_value=False)
        self.addCleanup(debian.stop)
        self.is_debian = debian.start()
        self.config = AgentConfig("test", "Return the input.",
                                  {"type": "object"}, 5)
        self.runner = AgentRunner()

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_success(self, run):
        paths = []

        def invoke(args, **kwargs):
            self.assertEqual(args[0], "/tools/codex")
            schema_path = Path(args[args.index("--output-schema") + 1])
            output_path = Path(args[args.index("--output-last-message") + 1])
            paths.extend([schema_path, output_path])
            self.assertEqual(json.loads(schema_path.read_text()), self.config.output_schema)
            self.assertIn(json.dumps({"value": 42}), kwargs["input"])
            self.assertTrue(kwargs["capture_output"])
            self.assertEqual(kwargs["timeout"], 5)
            self.assertEqual(args[-1], "-")
            self.assertEqual(args[2:4], ["--sandbox", "danger-full-access"])
            self.assertNotIn("--cd", args)
            self.assertNotIn("--ignore-user-config", args)
            self.assertNotIn("shell", kwargs)
            output_path.write_text("{\"answer\": 42}")
            return subprocess.CompletedProcess(args, 0, "stdout", "stderr")

        run.side_effect = invoke
        result = self.runner.run(self.config, {"value": 42})
        self.assertTrue(result.success)
        self.assertEqual(result.output, {"answer": 42})
        self.assertEqual(result.return_code, 0)
        self.assertIsNone(result.error)
        self.assertGreaterEqual(result.duration_seconds, 0)
        self.assertTrue(all(not path.exists() for path in paths))

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_debian_isolates_the_codex_session(self, run):
        self.is_debian.return_value = True

        def invoke(args, **kwargs):
            output_path = Path(args[args.index("--output-last-message") + 1])
            self.assertEqual(args[2:args.index("--skip-git-repo-check")], [
                "--sandbox", "read-only", "--cd", str(output_path.parent),
                "--ignore-user-config", "--ignore-rules",
                "-c", 'approval_policy="never"',
                "-c", "mcp_servers={}",
                "-c", 'web_search="disabled"',
                "--disable", "apps",
            ])
            output_path.write_text('{"answer": 42}', encoding="utf-8")
            return subprocess.CompletedProcess(args, 0)

        run.side_effect = invoke
        result = self.runner.run(self.config, {})
        self.assertTrue(result.success)
        self.assertEqual(result.output, {"answer": 42})
        run.assert_called_once()

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_timeout(self, run):
        run.side_effect = subprocess.TimeoutExpired("codex", 5)
        result = self.runner.run(self.config, {})
        self.assertFalse(result.success)
        self.assertIsNone(result.return_code)
        self.assertIn("timed out", result.error)
        run.assert_called_once()

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_invalid_json(self, run):
        def invoke(args, **kwargs):
            Path(args[args.index("--output-last-message") + 1]).write_text("not json")
            return subprocess.CompletedProcess(args, 0)
        run.side_effect = invoke
        result = self.runner.run(self.config, {})
        self.assertFalse(result.success)
        self.assertIn("invalid JSON", result.error)

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_missing_output(self, run):
        run.return_value = subprocess.CompletedProcess([], 0)
        result = self.runner.run(self.config, {})
        self.assertFalse(result.success)
        self.assertIn("did not write", result.error)

    @patch("agent_runtime.agent_runner.subprocess.run")
    def test_nonzero_exit(self, run):
        run.return_value = subprocess.CompletedProcess([], 7, "secret", "secret")
        result = self.runner.run(self.config, {})
        self.assertFalse(result.success)
        self.assertEqual(result.return_code, 7)
        self.assertNotIn("secret", result.error)
        run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
