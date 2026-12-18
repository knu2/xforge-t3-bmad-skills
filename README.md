# xforge-t3-bmad-skills

Reusable, team-ready **T3 Code + BMAD (`v7.1+`, `v7.2.x` recommended)** project bootstrap, orchestration, and handoff skills (`t3-bmad-init`, `t3-bmad-orchestrator`, and `t3-bmad-handoff`), built around the **"Federated Orchestrators, One Shared Git Board"** pattern.

## Skills Included

| Skill | Path | Purpose |
| --- | --- | --- |
| `t3-bmad-init` | [`skills/t3-bmad-init/SKILL.md`](skills/t3-bmad-init/SKILL.md) | Bootstraps a new or existing T3 project with BMAD (`v7.2+`), a separate Git BMad store (`_bmad-output`), `.gitignore`, GitHub-handle identity, optional `_bmad/custom/t3-bmad*.toml`, and the `<project>-bmad` CI guardrail (bundled in `assets/`). |
| `t3-bmad-orchestrator` | [`skills/t3-bmad-orchestrator/SKILL.md`](skills/t3-bmad-orchestrator/SKILL.md) | Runs the shared BMad board: enforces assignee ownership, claims unassigned ready tickets, delegates one async worktree worker per ticket, watches PRs, marks merged tickets `done`, and settles completed threads. |
| `t3-bmad-handoff` | [`skills/t3-bmad-handoff/SKILL.md`](skills/t3-bmad-handoff/SKILL.md) | Defines the worker handoff protocol: dynamic repo/store/identity discovery, bounded rebase-retry store publishing, `<app-base>` fast-forward and parallel worktree conflict rebasing, BMAD `v7.1+` worktree config inheritance, optional `hitl: true` Plan PRs, smoke-test `.env` provisioning, and timezone baton passes. |

## Installation

Install all 3 skills globally on **any machine or T3 Code environment** (macOS, Linux, or a linked remote host) via [`npx skills`](https://github.com/vercel-labs/skills):

```bash
# Global install (authenticated HTTPS — or use git@github.com:knu2/xforge-t3-bmad-skills.git for SSH)
# `--copy` is recommended because Antigravity blocks `read_file` on symlinks resolving into `~/.agents/skills/`.
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y

# Or install directly into a single project
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --skill '*' --copy -y
```

*(Skills are completely environment-agnostic and never assume a specific host. When using T3 Code with multiple linked environments, install the skills on each machine where you run threads and pick that environment when opening your project. If T3 Code's Antigravity provider still has symlinks into `~/.agents/skills/` under `~/.t3/userdata/providers/antigravity/*/config/skills/`, replace them with real copies using `cp -RL ~/.agents/skills/t3-bmad-*` or use Claude Code / Codex.)*

Set your standardized GitHub handle once so ticket claims match PR authorship across your team:

```bash
git config --global bmad.assignee "$(gh api user -q .login)"
```

## Starting a New T3 Project with BMAD

1. **Fast path (recommended):** Open your project folder in T3 Code and ask the agent to run **`t3-bmad-init`** (specifying `<org>/<project>`, whether to create `<org>/<project>-bmad`, any extra BMAD modules like `tea`, and whether to install the store CI guardrail).
2. **Thread 1 — Planning (`bmad`, project root):** Run `bmad` to orient `_bmad/custom/config.user.toml`, create your Brief / PRD / Architecture specs, and have Sofia (`bmad-agent-po`) generate the initiative, epics, and `tickets/tickets.toml` tree in `_bmad-output/`. Commit and push `_bmad-output/`.
3. **Thread 2 — Build Orchestrator (`t3-bmad-orchestrator`, project root on `main`):** Start a dedicated orchestrator thread following `t3-bmad-orchestrator` and `t3-bmad-handoff` to claim unassigned `ready_to_start` tickets and launch parallel async worktree workers.

See the full step-by-step walkthrough (including manual setup and teammate onboarding) in [**New Project Quickstart**](docs/new-project-quickstart.md).

## Key Multi-Developer Capabilities

1. **Self-Contained Project Bootstrap (`t3-bmad-init`):** Automates prerequisites, separate `<project>-bmad` store wiring, BMAD `v7.2+` installation, and CI guardrail setup in one idempotent flow.
2. **Zero Hardcoded Paths or Projects:** Dynamically derives main checkout root (`git rev-parse --git-common-dir`), store remote URL & tracking branch, app base branch, and GitHub-handle assignee identity.
3. **Bounded Rebase-Retry Locking (Max 3 Attempts):** Concurrent developers/workers touching different `*-plan.md` files rebase and push cleanly; true same-ticket claim races abort, drop the local claim, and move to the next unassigned ticket.
4. **Strict Ownership Filtering:** Claim only unassigned tickets (`assignee == ""`, optionally scoped to your epic lane), manage only `assignee == <me>`, and treat teammate-owned tickets as strictly read-only unless explicitly asked to take over.
5. **BMad Store CI Guardrail + Traceability + Webhooks:** Drop-in GitHub Actions workflow validating `tickets.py status`, `tickets.py next`, and auto-detected `v7.2+` `tickets.py trace` on pushes/PRs, plus optional webhook notifications on `blocked`/`built` transitions.
6. **Standardized Worktree `.env` Provisioning:** First-class support for 1Password (`op inject`), Doppler, and Infisical secret injection for smoke tests without committing secrets.

## Optional Project Configuration

Everything works out of the box with dynamic discovery. To customize per-repo or per-developer behavior without interfering with BMAD's `resolve_config.py --check`, copy the starter templates into your project's `_bmad/custom/` directory (or let `t3-bmad-init` do it for you):

- **Team defaults (committed):** [`templates/t3-bmad.toml`](templates/t3-bmad.toml) → `_bmad/custom/t3-bmad.toml`
- **Personal overrides (gitignored via `*.user.toml`):** [`templates/t3-bmad.user.toml`](templates/t3-bmad.user.toml) → `_bmad/custom/t3-bmad.user.toml`

## Repository Structure

```text
├── skills/
│   ├── t3-bmad-init/
│   │   ├── SKILL.md               # Project bootstrap skill (Steps 1–5)
│   │   └── assets/                # Self-contained starter templates bundled for `npx skills`
│   │       ├── bmad-store-guardrail.yml
│   │       ├── t3-bmad.toml
│   │       └── t3-bmad.user.toml
│   ├── t3-bmad-orchestrator/SKILL.md
│   └── t3-bmad-handoff/SKILL.md
├── docs/
│   ├── new-project-quickstart.md  # Step-by-step new project & teammate onboarding guide
│   ├── team-workflows.md          # 7 multi-developer team workflows
│   └── env-provisioning.md        # Worktree .env secret-injection guide
└── templates/
    ├── t3-bmad.toml               # Optional team config (_bmad/custom/t3-bmad.toml)
    ├── t3-bmad.user.toml          # Optional personal config (_bmad/custom/t3-bmad.user.toml)
    ├── github-actions/
    │   └── bmad-store-guardrail.yml  # CI validation (status/next/trace) + webhooks for <project>-bmad
    └── scripts/
        └── validate_bmad_store.py    # Local / CI store validation helper
```

## Documentation

- [Starting a New T3 Code Project with BMAD](docs/new-project-quickstart.md) — Fast path (`t3-bmad-init`), manual Steps 1–5 walkthrough, and teammate onboarding.
- [Multi-Developer Team Workflows](docs/team-workflows.md) — Epic lanes, cross-dev peer review via `watch_pull_request`, async `hitl: true` Plan PRs, role splits, timezone baton passes, compounding team intelligence, and shared cloud linked environments.
- [Worktree `.env` Provisioning](docs/env-provisioning.md) — Safe secret injection for delegated worktree smoke tests (1Password, Doppler, Infisical, and local fallback).
