# Multi-Developer Team Workflows (T3 Code + BMAD v7.1+ / v7.2.x)

This guide describes the **"Federated Orchestrators, One Shared Git Board"** architecture for scaling T3 Code + BMAD (`v7.1+`, `v7.2.x` recommended) across a multi-developer engineering team.

## Core Architecture

Every developer runs their own local T3 Code orchestrator thread (conducting parallel worktree build workers on their preferred provider/model). Developers coordinate asynchronously through four existing Git and BMAD primitives:

1. **Separate Git BMad store (`<project>-bmad` cloned at `_bmad-output`)** — acts as a distributed, versioned Kanban board and optimistic lock server via `git push` + bounded rebase-retry.
2. **Per-ticket `*-plan.md` + `assignee` (GitHub handle)** — provides atomic optimistic locking. Two developers claiming different tickets rebase cleanly; two developers racing to claim the same ticket hit a deterministic conflict or post-rebase `assignee` mismatch, causing the loser to drop the claim and move on.
3. **BMAD `v7.1+` 3-tier config** — committed `_bmad/custom/rules.toml`, `config.toml`, `<skill>.toml`, and `t3-bmad.toml` enforce team-wide standards; gitignored `*.user.toml` (`config.user.toml`, `rules.user.toml`, `t3-bmad.user.toml`) keeps personal provider/model preferences, active initiative, and lane filters isolated per developer and inherited read-only by worktrees via git `commondir`.
4. **Plan continuity (`after`, `gated_by`, `tickets.py note`)** — preserves architectural context across developer boundaries when Dev B starts a ticket that depends on Dev A's merged work.

---

## Standardizing Developer Identity

Every team member should use their **GitHub handle** as their BMad `assignee` so `CODEOWNERS`, PR authorship, and board ownership match unambiguously:

```bash
# Option 1: repo or global git config (recommended)
git config --global bmad.assignee "$(gh api user -q .login)"

# Option 2: per-project gitignored override in _bmad/custom/t3-bmad.user.toml
# assignee = "your-github-handle"
```

Resolution precedence in `t3-bmad-handoff`:
1. Explicit assignee given in the prompt
2. `_bmad/custom/t3-bmad.user.toml` (`assignee`)
3. `git config bmad.assignee`
4. `gh api user -q .login`
5. Fallback to `git config user.name` (avoid in multi-dev repos)

---

## The 7 Team Workflows

### 1. Epic Lanes with Automatic Dependency Handoffs

Each developer scopes their orchestrator to one or more epics using `_bmad/custom/t3-bmad.user.toml`:

```toml
assignee = "alice"
epics = ["epic-auth-v2", "epic-billing"]
```

- Alice's orchestrator only claims unassigned `ready_to_start` tickets inside her lane and only manages tickets where `assignee == "alice"`.
- Cross-epic dependencies declared with `after` (ticket-level) or `gated_by` (epic-level) stay blocked until the owning developer's app PR is merged and marked `done` (and for `gated_by`, the completed epic's `epic-<slug>.md` is updated to `status: done`).
- Once pushed to `<project>-bmad`, the downstream developer's next `tickets.py next` automatically surfaces the newly unblocked tickets — no standup or manual ping required.

### 2. Cross-Dev Peer Review via `watch_pull_request`

- The owning developer's orchestrator drives Checkpoint 1 and delegates the worktree build.
- At `built`, the worker opens the app PR against the base branch and assigns a teammate (via GitHub `CODEOWNERS` or `reviewers` in `_bmad/custom/t3-bmad.toml`).
- The orchestrator calls `watch_pull_request` and ends its turn.
- When a teammate requests changes, T3 wakes the owning developer's orchestrator, which relays actionable review feedback to `childThreadId` via `t3_thread_send` (or applies trivial fixes directly) and re-watches after the push.
- Once merged, the owning developer's orchestrator marks the ticket `done`, pushes `_bmad-output` with bounded rebase-retry, and settles the child thread.

### 3. Async "Plan PRs" for High-Risk Tickets (`hitl: true`)

For risky architectural changes, schema migrations, or cross-team contracts where solo Checkpoint 1 approval isn't enough, enable Plan PRs in committed `_bmad/custom/t3-bmad.toml`:

```toml
plan_pr_for_hitl = true
```

When a ticket has `hitl: true` or `plan_checkpoint` (or the human explicitly asks for a Plan PR):
1. At Checkpoint 1, the worker commits the draft `*-plan.md` on a short-lived branch `plan/<slug>` in `_bmad-output`, pushes it to `<store-origin>`, opens a Plan PR targeting `<store-branch>`, links it, and ends its turn without writing app code.
2. GitHub Actions (`bmad-store-guardrail.yml`) validates frontmatter and tree integrity on the Plan PR.
3. The orchestrator shares the Plan PR URL and calls `watch_pull_request` on it.
4. Teammates review the design asynchronously in GitHub PR comments.
5. Once approved (or if changes are requested), the orchestrator relays the decision/feedback to `childThreadId` via `t3_thread_send`. After the Plan PR merges, the worker syncs `_bmad-output` back to `origin/<store-branch>` and executes the build.

### 4. Role Split ("Spec & Strategy" vs "Build Conductors")

Because specification artifacts and tickets live in the shared `<project>-bmad` store:
- **Spec & Strategy operators** (PM, Architect, Tech Lead) run BMAD discovery/planning/refinement skills to refine epics, resolve `unknown` items, answer open questions, and flip `refined: true` — leaving `assignee` empty.
- **Build Conductors** (engineers) run `t3-bmad-orchestrator` against refined, unassigned `ready_to_start` tickets.
- Clean separation means build workers never waste tokens on underspecified tickets (`refine == true && refined == false` is automatically skipped).

### 5. Timezone "Baton Pass"

When handing an in-progress ticket to a teammate in another timezone (or returning it to the pool):

1. **Outgoing developer:**
   - Commit WIP app changes on the feature branch and push the branch to `origin`.
   - Update `*-plan.md` in `_bmad-output` with completed steps, remaining items, and the exact WIP branch name.
   - Reassign the ticket:
     ```bash
     uv run "_bmad/method/scripts/tickets.py" --project-root . mark <ref> in-progress --assignee "<next-handle>"
     # Or unassign back to the pool:
     uv run "_bmad/method/scripts/tickets.py" --project-root . mark <ref> in-progress --assignee ""
     ```
   - Commit and push `_bmad-output` using bounded rebase-retry.
2. **Incoming developer:**
   - Pull `_bmad-output`, confirm `assignee == <me>` (or receive explicit human approval to take over), and read `*-plan.md`.
   - Fetch the WIP branch from `origin` and continue from that branch rather than re-branching from the base branch.
   - Any model/provider works seamlessly because all state lives in Git (WIP branch + plan file), not in the outgoing developer's local chat history.

### 6. Compounding Team Intelligence

When PR peer reviews uncover recurring pitfalls, style rules, or architectural invariants:
- Promote the lesson into committed **`_bmad/custom/rules.toml`** (for BMAD workflow rules) or **`AGENTS.md`** / project context (via `bmad-project-context`).
- Because `_bmad/custom/rules.toml` is committed to the app repo, every developer's future worktree build worker automatically inherits the rule on its very next run.

### 7. Shared Heavy Linked Environment

For tickets that require Docker, GPUs, large local databases, or heavy integration suites that strain a laptop:
- Link a shared cloud VM (e.g., a dedicated Linux build host) in T3 Code via `t3_environment_links`.
- Developers keep running lightweight tickets locally on their laptops while routing heavy infra/Docker tickets to the linked cloud environment (or handing off a thread via `t3_thread_handoff`).
- Because the BMad store (`_bmad-output`) is synced via Git and every developer uses their GitHub handle as `assignee`, local and cloud orchestrators share the exact same board safely.
