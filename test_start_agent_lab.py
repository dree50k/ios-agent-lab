"""Tests for the interactive launcher without starting Codex."""

import subprocess
import unittest
from unittest.mock import patch
import tomllib

import start_agent_lab
from agent_runtime import platform_support


def config_overrides(command):
    return [value for flag, value in zip(command, command[1:]) if flag == "-c"]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        transport = patch.object(start_agent_lab, "use_stdio", return_value=False)
        executable = patch.object(start_agent_lab, "find_codex", return_value="/tools/codex")
        transport.start()
        executable.start()
        self.addCleanup(transport.stop)
        self.addCleanup(executable.stop)

    def test_launches_after_real_server_responds_and_preserves_stdio(self):
        def run(command, **kwargs):
            self.assertEqual(kwargs, {"check": False})
            self.assertEqual(command[0], "/tools/codex")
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


class StdioLauncherTests(unittest.TestCase):
    def test_selects_stdio_on_debian_and_derivatives(self):
        with patch.object(start_agent_lab.sys, "platform", "linux"):
            for release in ({"ID": "debian"}, {"ID": "raspbian", "ID_LIKE": "debian"}):
                with patch.object(platform_support.platform, "freedesktop_os_release", return_value=release):
                    self.assertTrue(start_agent_lab.use_stdio())
            with patch.object(platform_support.platform, "freedesktop_os_release", side_effect=OSError):
                self.assertFalse(start_agent_lab.use_stdio())

    def test_preserves_http_on_ios(self):
        with patch.object(start_agent_lab.sys, "platform", "ios"):
            self.assertFalse(start_agent_lab.use_stdio())

    def test_stdio_preapproves_only_the_two_named_tools(self):
        overrides = config_overrides(start_agent_lab.stdio_command("/tools/codex"))
        approvals = [value for value in overrides if "approval_mode" in value]
        self.assertCountEqual(approvals, [
            'mcp_servers.agent-lab.tools.get_server_info.approval_mode="approve"',
            'mcp_servers.agent-lab.tools.get_bitcoin_indicators.approval_mode="approve"',
        ])
        registration = next(value for value in overrides if value.startswith("mcp_servers.agent-lab="))
        self.assertTrue(all(overrides.index(value) > overrides.index(registration) for value in approvals))

    def test_http_has_no_tool_approval_overrides(self):
        command = start_agent_lab.codex_command("http://127.0.0.1:1234/mcp")
        self.assertFalse(any("approval_mode" in value for value in config_overrides(command)))

    @patch.object(start_agent_lab, "find_codex", return_value="/tools/codex")
    @patch.object(start_agent_lab, "use_stdio", return_value=True)
    @patch.object(start_agent_lab, "run_http")
    @patch.object(start_agent_lab.subprocess, "run")
    def test_native_registration_and_terminal_inheritance(self, run, http, stdio, executable):
        run.return_value.returncode = 7
        self.assertEqual(start_agent_lab.main(), 7)
        http.assert_not_called()
        (command,), kwargs = run.call_args
        self.assertEqual(kwargs, {"cwd": start_agent_lab.PROJECT_ROOT, "check": False})
        self.assertEqual(command[0], "/tools/codex")
        self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
        self.assertEqual(command[command.index("--ask-for-approval") + 1], "never")
        registrations = [value for value in config_overrides(command) if "approval_mode" not in value]
        overrides = tomllib.loads("\n".join(registrations))
        registration = overrides["mcp_servers"]["agent-lab"]
        self.assertEqual(registration["command"], start_agent_lab.sys.executable)
        self.assertEqual(registration["args"], ["-B", "-m", "mcp_server.server"])
        self.assertEqual(registration["cwd"], str(start_agent_lab.PROJECT_ROOT))
        self.assertFalse(overrides["mcp_servers"]["agent_lab_http"]["enabled"])

    @patch.object(start_agent_lab, "find_codex", return_value="/tools/codex")
    @patch.object(start_agent_lab, "use_stdio", return_value=True)
    @patch.object(start_agent_lab.subprocess, "run")
    def test_interrupt_returns_130(self, run, stdio, executable):
        run.return_value.returncode = -2
        self.assertEqual(start_agent_lab.main(), 130)
        run.side_effect = KeyboardInterrupt
        self.assertEqual(start_agent_lab.main(), 130)


if __name__ == "__main__":
    unittest.main()
