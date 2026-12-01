import json
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .codex_executable import find_codex
from .platform_support import is_debian


@dataclass
class AgentConfig:
    name: str
    instructions: str
    output_schema: dict[str, Any]
    timeout_seconds: float


@dataclass
class AgentResult:
    agent_name: str
    success: bool
    output: Any | None
    duration_seconds: float
    return_code: int | None
    error: str | None


class AgentRunner:
    def run(self, config: AgentConfig, input_data: Any) -> AgentResult:
        start = time.monotonic()
        return_code = None
        output = None
        error = None
        try:
            input_json = json.dumps(input_data, allow_nan=False)
            schema_json = json.dumps(config.output_schema, allow_nan=False)
            with tempfile.TemporaryDirectory() as directory:
                schema_path = Path(directory) / "schema.json"
                output_path = Path(directory) / "output.json"
                schema_path.write_text(schema_json, encoding="utf-8")
                prompt = f"{config.instructions}\n\nInput JSON:\n{input_json}"
                command = [find_codex(), "exec"]
                if is_debian():
                    # The CLI writes the response itself, outside its shell sandbox.
                    command.extend([
                        "--sandbox", "read-only", "--cd", directory,
                        "--ignore-user-config", "--ignore-rules",
                        "-c", 'approval_policy="never"',
                        "-c", "mcp_servers={}",
                        "-c", "web_search=\"disabled\"",
                        "--disable", "apps",
                    ])
                else:
                    command.extend(["--sandbox", "danger-full-access"])
                completed = subprocess.run(
                    [*command,
                     "--skip-git-repo-check", "--ephemeral", "--color", "never",
                     "--output-schema", str(schema_path),
                     "--output-last-message", str(output_path), "-"],
                    input=prompt, text=True, capture_output=True,
                    timeout=config.timeout_seconds, check=False,
                )
                return_code = completed.returncode
                if return_code != 0:
                    error = "Codex exited with a nonzero status."
                elif not output_path.is_file():
                    error = "Codex did not write a final response."
                else:
                    try:
                        output = json.loads(output_path.read_text(encoding="utf-8"),
                                            parse_constant=_reject_constant)
                    except (ValueError, UnicodeError):
                        error = "Codex wrote an invalid JSON response."
        except subprocess.TimeoutExpired:
            error = "Codex timed out."
        except (TypeError, ValueError):
            error = "Input or output schema is not valid JSON."
        except OSError:
            error = "Could not run Codex or access temporary files."
        return AgentResult(config.name, error is None, output,
                           time.monotonic() - start, return_code, error)


def _reject_constant(value: str) -> None:
    raise ValueError("Non-finite JSON number")
