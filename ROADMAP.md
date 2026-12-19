# iOS Agent Lab — Roadmap

A lightweight plan for developing iOS Agent Lab as an educational, open-source agent infrastructure project. Work is organized across the two independent platform branches. Targets are indicative; there are no promised release dates.

## Version overview

| Target | Focus | Status |
| --- | --- | --- |
| v0.1.0 | Initial iOS implementation, MCP server, shared agent runtime, Bitcoin example; Debian ARM64 variant | Implemented and verified on devices |
| v0.2.0 | Security & Hardening | Planned |
| v0.3.0 | Extensible agent architecture | Proposed; scope not committed |

Version numbers are roadmap targets, not a claim that GitHub release objects or tags have been published.

## v0.2.0 — Security & Hardening

Track the implementation and acceptance criteria in the following issues:

- [ ] [Explicit opt-in for unrestricted Codex execution](https://github.com/dree50k/ios-agent-lab/issues/2)
- [ ] [HTTP MCP authentication and transport hardening](https://github.com/dree50k/ios-agent-lab/issues/3)
- [ ] [Strengthen AgentRunner isolation and credential handling](https://github.com/dree50k/ios-agent-lab/issues/4)
- [ ] [Separate offline and live integration tests](https://github.com/dree50k/ios-agent-lab/issues/5)

### Definition of done

- Security changes are reviewed, documented, and backed by regression tests.
- The default test workflow is offline; live checks are explicitly opt-in.
- The iPhone/a-Shell (HTTP) and Raspberry Pi/Debian ARM64 (stdio) launchers are verified independently on their supported devices.
- Known limitations are recorded in [SECURITY.md](SECURITY.md). No claim of production readiness is made.

## v0.3.0 — Extensible agent architecture (proposed)

- Explore reusable agent interfaces and configuration.
- Evaluate a safer, extensible tool registry and structured output validation.
- Keep platform-specific runtime boundaries explicit and preserve the minimal Python-first implementation.

## Branch policy

- [master](https://github.com/dree50k/ios-agent-lab/tree/master): original iPhone/a-Shell implementation.
- [feature/debian-arm64-migration](https://github.com/dree50k/ios-agent-lab/tree/feature/debian-arm64-migration): Debian ARM64 implementation, with a-Shell fallback retained.
- `archive/merged-master`: historical archive; not an active development target.

Develop and test changes against the intended platform branch. Review and port shared changes independently; do not merge the two platform branches by default. See the [README](README.md) for installation, architecture and verified baseline results.

## Contributing

Use [GitHub Issues](https://github.com/dree50k/ios-agent-lab/issues) for proposals, progress and acceptance criteria. Report security-sensitive findings privately as described in [SECURITY.md](SECURITY.md). Do not share secrets or sensitive logs in public issues.
