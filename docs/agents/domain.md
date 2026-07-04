# Domain Docs

This repo uses a single-context domain-doc layout.

## Before exploring, read these

- `CONTEXT.md` at the repo root.
- `docs/adr/` for architecture decision records that touch the area being changed.

If these files do not exist or are empty, proceed silently.

## Layout

- Root `CONTEXT.md` stores the project domain language and glossary.
- Root `docs/adr/` stores architecture decision records.
- Do not use `CONTEXT-MAP.md` unless this later becomes a multi-context repo.

## Use the glossary's vocabulary

When naming domain concepts in issues, PRDs, tests, or implementation notes, use the terms from `CONTEXT.md`.

## Flag ADR Conflicts

If a proposed change contradicts an existing ADR, surface the conflict explicitly.
