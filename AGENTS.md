# Runtime environment

- a-Shell on iOS, ARM64.
- Python 3.13.
- Not a conventional Unix environment.

# Execution rules

- Execute shell commands sequentially.
- Use foreground execution only.
- Wait for each command to complete.
- Never use parallel shell execution.
- Avoid background processes and heredocs.
- If a command stalls, stop and report it.
- Only modify files within this project.

# Development rules

- Follow Clean Code principles.
- Preserve all functional requirements.
- Write unit tests.
- Never claim tests passed without
  actual execution results.
