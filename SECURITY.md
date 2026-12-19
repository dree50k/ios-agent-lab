# Security policy

## Scope and support

iOS Agent Lab is an educational proof of concept, not production-ready
software or a financial advisory tool. Security fixes are considered on a
best-effort basis for the current heads of:

- `master` (iPhone / a-Shell)
- `feature/debian-arm64-migration` (Raspberry Pi / Debian ARM64)

`archive/merged-master` is a historical snapshot and is not maintained.

## Safe use

- Review the launcher and runtime before running them. The iOS/a-Shell
  launcher and non-Debian fallback request `danger-full-access`; Codex may
  access or modify files and credentials available to the OS user. On Debian,
  the launcher requests a read-only shell sandbox and no approval escalation.
  Read-only is not a confidentiality boundary; tool access is separate from
  shell sandboxing. The Debian launcher preapproves the two Agent Lab MCP tools.
- Keep the HTTP MCP endpoint on loopback. It has no client authentication;
  local processes may invoke its tools. Origin validation is not authentication.
  Do not bind it to a public interface, forward its port or expose it via a
  reverse proxy without a separate security design.
- Use trusted inputs and an isolated, least-privilege environment. Prompt
  instructions alone cannot enforce restrictions. Do not run with elevated
  privileges or against confidential repositories or customer data.
- Codex uses remote inference; prompts and relevant context may be transferred
  to the configured service. Bitvavo requests use public market data.
  This project is not a fully offline, on-device LLM.
- Keep SSH keys, auth files, tokens, generated reports and local debug logs
  outside Git. Never share private keys or credentials. Review staged changes
  and run a secret scan before pushing. If a credential is exposed, revoke
  or rotate it promptly; removing it in a later commit is not sufficient.
- Run the documented offline unit suites first. Full test discovery can
  invoke an authenticated Codex session, with possible network use and costs.

## Reporting vulnerabilities

Use the repository's [Security tab](https://github.com/dree50k/ios-agent-lab/security)
and private vulnerability reporting if enabled. If private reporting is not
available, contact the maintainer privately through a suitable channel;
do not post secrets, exploit details or sensitive logs in public issues.

Include the affected branch and commit, platform and versions, a
minimal sanitized reproduction, expected versus actual behavior, and
the impact. Reports are handled on a best-effort basis; no response or
remediation deadline is promised.

See the platform-specific [README](README.md) for additional limitations.
