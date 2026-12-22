# AGENTS.md

Instructions for coding agents working on Enterich. `CLAUDE.md` imports this file; edit the rules here.

## Project

Enterich: an MCP server for ERPNext with a fixed tool list, tokens from an external OAuth authorization server, and only the rights of one ERPNext agent user. See `README.md`.

The repository is public: `Interlusion/enterich`.

## Rules

- **Nothing specific to one deployment goes into this repository**: no hostnames, realm or client names, user IDs, company names, credentials, or a site's tool selection. Configuration comes from environment variables; examples use placeholders such as `erp.example.com`.
- **Secrets never in Git**, and never in logs: API keys, secrets, access and refresh tokens.
- **Tools have a fixed purpose and input schema.** No tool takes a DocType, method name, field list or file path as input.
- **No limit may depend on the MCP client asking for approval.**
- The project is **Enterich** in prose, `enterich` as an identifier (package, command, repository, image), `ENTERICH_` for variables.
- The names "ERPNext" and "Frappe" don't go into the project or package name (Frappe's trademark policy); descriptions may say "for ERPNext".
- Container images are pushed only by the release workflow, from a version tag (`docs/arc42/adr/ADR-004-releases-and-image.md`).

## Docs

Start at `docs/README.md`. The specs in `docs/specs/` are the contract: a new operation or a changed input starts there, then tests, then code. The development guide's rules for changes (`docs/guides/development.md`) say each step in full; the rules here are the ones never to miss.

- **Tests first** where a spec's Definition of Done describes the behaviour: write the failing test from it, run it red, then write the code. Commit the tests before the code (`test:` then `feat:`). Infrastructure (image, CI) and trying out a library's behaviour are exceptions; turn what you learn into a test afterwards.
- For any operation, read REQ-001 (`docs/specs/req-001-core.md`) and the operation's area spec; REQ-001's Requirement Rules say how they relate. For access, configuration, logging or limits, read REQ-002 (`docs/specs/req-002-service.md`); the operations offered, the drafts per hour and the limits on results are REQ-001's.
- Which area an operation belongs to follows the rule and map in `docs/specs/README.md`, not judgement.
- Write requirement IDs in full, as the specs index says (`REQ-004-PRS-F005`, not `PRS-F005`), each by name, never as a range.
- In a spec with case keys, a test names the cases of the Definitions of Done it proves by their keys, in a comment above it (`# REQ-004-D001`), and the spec names no test ([specs index](docs/specs/README.md#ids)).
- For a release, follow the releasing guide (`docs/guides/releasing.md`), its section for agents included.

## Conventions

- Conventional Commits: `feat`, `fix`, `docs`, `ci`, `chore`, `refactor`, `test`.
- Keep scripts and agents off `api.github.com` (60 requests/h unauthenticated): use `git ls-remote`, `raw.githubusercontent.com`, `releases.atom`. The workflows' two authenticated exceptions are in the development guide.
- Markdown: one line per paragraph, no hard wrapping. `mdformat` formats it (config in `.mdformat.toml`).
- Commit or push only when the operator asks. The improvement pipeline commits and pushes on its own, on `auto/` branches only, and never changes the specs, ADRs or this file ([ADR-008](docs/arc42/adr/ADR-008-improvement-pipeline.md)).
