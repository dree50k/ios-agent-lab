"""Tests for the interactive launcher without starting Codex."""

import subprocess
import unittest
from unittest.mock import patch

import start_agent_lab


class LauncherTests(unittest.TestCase):
    def test_launches_after_real_server_responds_and_preserves_stdio(self):
        def run(command, **kwargs):
            self.assertEqual(kwargs, {"check": False})
            self.assertIn("--no-daemon", command)
            self.assertIn("--no-alt-screen", command)
            self.assertEqual(command[command.index("--sandbox") + 1], "danger-full-access")
            self.assertEqual(command[command.index("--ask-for-approval") + 1], "on-request")
            self.assertIn("mcp_servers.agent-lab.enabled=false", command)
            config = next(item for item in command if item.startswith("mcp_servers.agent_lab_http.url="))
            self.assertRegex(config, r'^mcp_servers\.agent_lab_http\.url="http://127\.0\.0\.1:\d+/mcp"$')
            return subprocess.CompletedProcess(command, 7)

        with patch.object(start_agent_lab.subprocess, "run", side_effect=run):
            self.assertEqual(start_agent_lab.main(), 7)

    def test_readiness_failure_prevents_launch_and_closes_server(self):
        with patch.object(start_agent_lab, "wait_until_ready", side_effect=TimeoutError("not ready")):
            with patch.object(start_agent_lab.subprocess, "run") as run:
                self.assertEqual(start_agent_lab.main(), 1)
                run.assert_not_called()

    def test_interrupt_stops_server(self):
        with patch.object(start_agent_lab.subprocess, "run", side_effect=KeyboardInterrupt):
            self.assertEqual(start_agent_lab.main(), 130)


if __name__ == "__main__":
    unittest.main()
