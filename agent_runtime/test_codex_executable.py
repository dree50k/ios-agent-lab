import os
from pathlib import Path
import unittest
from unittest.mock import patch

from agent_runtime.codex_executable import find_codex


class CodexExecutableTests(unittest.TestCase):
    @patch.dict(os.environ, {"CODEX_EXECUTABLE": "/chosen/codex"}, clear=True)
    @patch("agent_runtime.codex_executable.shutil.which", return_value="/chosen/codex")
    def test_explicit_override_wins(self, which):
        self.assertEqual(find_codex(), "/chosen/codex")
        which.assert_called_once_with("/chosen/codex")

    @patch.dict(os.environ, {"CODEX_EXECUTABLE": "codex"}, clear=True)
    def test_relative_override_is_rejected(self):
        with self.assertRaisesRegex(FileNotFoundError, "absolute path"):
            find_codex()

    @patch.dict(os.environ, {"PATH": "/tools"}, clear=True)
    @patch("agent_runtime.codex_executable.shutil.which", return_value="/tools/codex")
    def test_uses_path(self, which):
        self.assertEqual(find_codex(), "/tools/codex")
        which.assert_called_once_with("codex")

    @patch.dict(os.environ, {"PATH": "/release/codex-path:/usr/bin"}, clear=True)
    @patch("agent_runtime.codex_executable.shutil.which", side_effect=[None, "/release/bin/codex"])
    def test_finds_binary_next_to_daemon_helper_directory(self, which):
        self.assertEqual(find_codex(), "/release/bin/codex")
        which.assert_called_with("/release/bin/codex")

    @patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True)
    @patch("agent_runtime.codex_executable.Path.home", return_value=Path("/example"))
    @patch("agent_runtime.codex_executable.shutil.which", side_effect=[None, "/example/.npm-global/bin/codex"])
    def test_finds_user_npm_prefix_without_interactive_path(self, which, home):
        self.assertEqual(find_codex(), "/example/.npm-global/bin/codex")

    @patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True)
    @patch("agent_runtime.codex_executable.shutil.which", return_value=None)
    def test_reports_missing_executable(self, which):
        with self.assertRaisesRegex(FileNotFoundError, "Add it to PATH"):
            find_codex()
