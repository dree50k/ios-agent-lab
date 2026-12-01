"""Find Codex without relying on interactive shell startup files."""

import os
from pathlib import Path
import shutil


def find_codex():
    override = os.environ.get("CODEX_EXECUTABLE")
    if override is not None:
        if Path(override).is_absolute() and shutil.which(override):
            return override
        raise FileNotFoundError("CODEX_EXECUTABLE must point to an executable absolute path.")

    executable = shutil.which("codex")
    if executable:
        return os.path.abspath(executable)

    for entry in os.get_exec_path():
        path = Path(entry)
        if path.name == "codex-path":
            executable = shutil.which(str(path.parent.absolute() / "bin" / "codex"))
            if executable:
                return executable

    executable = shutil.which(str(Path.home() / ".npm-global" / "bin" / "codex"))
    if executable:
        return executable
    raise FileNotFoundError("Codex was not found. Add it to PATH or set CODEX_EXECUTABLE.")
