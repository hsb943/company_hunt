# Issue tracker: GitHub

Issues and PRDs for this repo live as GitHub issues. Use the `gh` CLI for all operations.

Repository: `hsb943/company_hunt`

## Conventions

- Create an issue: use `gh issue create`.
- Read an issue: use `gh issue view <number> --comments`.
- List issues: use `gh issue list` with appropriate state and label filters.
- Comment on an issue: use `gh issue comment <number>`.
- Apply or remove labels: use `gh issue edit <number> --add-label` or `--remove-label`.
- Close an issue: use `gh issue close <number>`.

Infer the repo from `git remote -v`; `gh` does this automatically when run inside a clone.

## Pull requests as a triage surface

PRs as a request surface: no.

Do not triage external pull requests as incoming requests for this repo unless this setting is changed later.

## When a skill says "publish to the issue tracker"

Create a GitHub issue.

## When a skill says "fetch the relevant ticket"

Run `gh issue view <number> --comments`.
