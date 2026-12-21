# xforge-t3-bmad-skills

Reusable, team-ready **T3 Code + BMAD v7.1.0** orchestration and handoff skills (`t3-bmad-orchestrator` and `t3-bmad-handoff`), built around the **"Federated Orchestrators, One Shared Git Board"** pattern.

## Skills Included

| Skill | Path | Purpose |
| --- | --- | --- |
| `t3-bmad-orchestrator` | [`skills/t3-bmad-orchestrator/SKILL.md`](skills/t3-bmad-orchestrator/SKILL.md) | Runs the shared BMad board: enforces assignee ownership, claims unassigned ready tickets, delegates one async worktree worker per ticket, watches PRs, marks merged tickets `done`, and settles completed threads. |
| `t3-bmad-handoff` | [`skills/t3-bmad-handoff/SKILL.md`](skills/t3-bmad-handoff/SKILL.md) | Defines the worker handoff protocol: dynamic repo/store/identity discovery, bounded rebase-retry store publishing, BMAD v7.1.0 worktree config inheritance, optional `hitl: true` Plan PRs, smoke-test `.env` provisioning, and timezone baton passes. |

## Installation

Install directly into `~/.agents/skills/` (or a project's `.agents/skills/`) via [`npx skills`](https://github.com/vercel-labs/skills):

```bash
# Global install for your developer machine (private repo via SSH or authenticated HTTPS)
npx skills add git@github.com:knu2/xforge-t3-bmad-skills.git --global

# Or install directly into a single project
npx skills add git@github.com:knu2/xforge-t3-bmad-skills.git
```

Set your standardized GitHub handle once so ticket claims match PR authorship across your team:

```bash
git config --global bmad.assignee "$(gh api user -q .login)"
```

## Key Multi-Developer Capabilities

1. **Zero Hardcoded Paths or Projects:** Dynamically derives main checkout root (`git rev-parse --git-common-dir`), store remote URL & tracking branch, app base branch, and GitHub-handle assignee identity.
2. **Bounded Rebase-Retry Locking (Max 3 Attempts):** Concurrent developers/workers touching different `*-plan.md` files rebase and push cleanly; true same-ticket claim races abort, drop the local claim, and move to the next unassigned ticket.
3. **Strict Ownership Filtering:** Claim only unassigned tickets (`assignee == ""`, optionally scoped to your epic lane), manage only `assignee == <me>`, and treat teammate-owned tickets as strictly read-only unless explicitly asked to take over.
4. **BMad Store CI Guardrail + Webhook Hooks:** Drop-in GitHub Actions workflow validating `tickets.py status` and `tickets.py next` on pushes/PRs, plus optional webhook notifications on `blocked`/`built` transitions.
5. **Standardized Worktree `.env` Provisioning:** First-class support for 1Password (`op inject`), Doppler, and Infisical secret injection for smoke tests without committing secrets.

## Optional Project Configuration

Everything works out of the box with dynamic discovery. To customize per-repo or per-developer behavior without interfering with BMAD's `resolve_config.py --check`, copy the starter templates into your project's `_bmad/custom/` directory:

- **Team defaults (committed):** [`templates/t3-bmad.toml`](templates/t3-bmad.toml) → `_bmad/custom/t3-bmad.toml`
- **Personal overrides (gitignored via `*.user.toml`):** [`templates/t3-bmad.user.toml`](templates/t3-bmad.user.toml) → `_bmad/custom/t3-bmad.user.toml`

## Repository Structure

```text
├── skills/
│   ├── t3-bmad-orchestrator/SKILL.md
│   └── t3-bmad-handoff/SKILL.md
├── docs/
│   ├── team-workflows.md          # 7 multi-developer team workflows
│   └── env-provisioning.md        # Worktree .env secret-injection guide
└── templates/
    ├── t3-bmad.toml               # Optional team config (_bmad/custom/t3-bmad.toml)
    ├── t3-bmad.user.toml          # Optional personal config (_bmad/custom/t3-bmad.user.toml)
    ├── github-actions/
    │   └── bmad-store-guardrail.yml  # CI validation + blocked/built webhooks for <project>-bmad
    └── scripts/
        └── validate_bmad_store.py    # Local / CI store validation helper
```

## Documentation

- [Multi-Developer Team Workflows](docs/team-workflows.md) — Epic lanes, cross-dev peer review via `watch_pull_request`, async `hitl: true` Plan PRs, role splits, timezone baton passes, compounding team intelligence, and shared cloud linked environments.
- [Worktree `.env` Provisioning](docs/env-provisioning.md) — Safe secret injection for delegated worktree smoke tests (1Password, Doppler, Infisical, and local fallback).
