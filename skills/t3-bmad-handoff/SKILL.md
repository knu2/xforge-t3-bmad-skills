---
name: t3-bmad-handoff
description: >-
  Hands a BMad ticket to a delegated build worker in single- or multi-developer
  repos. Derives project paths, store remotes, and GitHub-handle ownership
  dynamically; coordinates shared BMad store pushes with bounded rebase-retry;
  and runs each worker in its own worktree, ending its turn at each human
  checkpoint so the parent is woken. Use when starting, resuming, or handing
  off a BMad build, or when asked how the BMad store, tickets, and delegated
  workers fit together.
---

# T3 BMad handoff

The app repo and the BMad store are separate git repositories. A new worktree does not contain the gitignored store.

Follow the installed `bmad-build` skill for the build itself. `bmad-build` commits locally and never pushes. The worker pushes the store and, at `built`, the app branch, then ends its turn. The parent marks `done` only after the app pull request is merged.

## Layout

| Piece | Where | What a delegated worktree receives |
| --- | --- | --- |
| App code | the project repo | a prepared checkout from the parent commit via `isolation: "worktree"` (includes committed `_bmad/custom/rules.toml`, `t3-bmad.toml`, and `<skill>.toml` overrides) |
| BMad store | `{project}/_bmad-output`, its own `.git`, gitignored by the app | nothing, until the worker clones the store's `origin` (`output_folder` inside `{project-root}` does not fall back across worktrees, preserving parallel worker isolation) |
| Personal config & active initiative | `{project}/_bmad/custom/config.user.toml` (plus `rules.user.toml`, `t3-bmad.user.toml`, `<skill>.user.toml`), gitignored via `*.user.toml` | BMAD `v7.1+` inherits `config.user.toml`, `rules.user.toml`, and `<skill>.user.toml` read-only from the main checkout via git `commondir` when absent locally; do not shadow them with a worktree-local file unless `active_initiative` is unset (with multiple containers) or points to another initiative |
| Secrets | secret manager (`op`, `doppler`, `infisical`) or `.env` in the main checkout only | nothing; the worker provisions or copies `.env` only when running a local smoke test |

BMAD `v7.1+` `tickets.py` requires the `tickets/` subfolder layout (initiative `tickets/tickets.toml` and epic `tickets/tickets.toml`). Ticket status lives in the plan (`<type>-<slug>-plan.md`, or `<type>-<slug>-<id>-plan.md` on `v7.2+` collision fallback) beside the leaf inside the epic's `tickets/` folder (or directly in `backlog/`). Recognized plan statuses in `tickets.py` are `draft`, `ready-for-dev`, `in-progress`, `in-review`, `built`, `done`, `blocked`, and `dropped`. `bmad-build` stops at `built`.

`tickets.py next` still lists a ticket after it has an assignee. Read `assignee` from `find`. Start a ticket only when that field is empty, or when it names `<me>` resuming their own work (or an explicit human-approved takeover).

## Dynamic discovery and optional config

Derive every project value dynamically — never hardcode project paths, branches, or store URLs:

```bash
# Main checkout root (portable across Linux/macOS, main checkout, worktree, and subdirs)
MAIN_ROOT="$(cd "$(git rev-parse --git-common-dir)/.." && pwd -P)"

# BMad store remote URL and default branch (run from main checkout)
STORE_ORIGIN="$(git -C _bmad-output remote get-url origin)"
STORE_BRANCH="$(
  git -C _bmad-output rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null \
    | sed 's|^origin/||'
)"
[ -z "$STORE_BRANCH" ] && STORE_BRANCH="$(
  git -C _bmad-output symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null \
    | sed 's|^origin/||'
)"
[ -z "$STORE_BRANCH" ] && STORE_BRANCH="$(git -C _bmad-output branch --show-current)"

# App base branch (current branch in main checkout, or origin/HEAD if detached)
APP_BASE="$(git -C "$MAIN_ROOT" branch --show-current)"
[ -z "$APP_BASE" ] && APP_BASE="$(
  git -C "$MAIN_ROOT" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null \
    | sed 's|^origin/||'
)"

# Standardized assignee identity (GitHub handle preferred for multi-dev consistency)
ASSIGNEE="$(git config bmad.assignee || true)"
[ -z "$ASSIGNEE" ] && ASSIGNEE="$(gh api user -q .login 2>/dev/null || true)"
[ -z "$ASSIGNEE" ] && ASSIGNEE="$(git config user.name || true)"
```

Precedence for `ASSIGNEE`: explicit user override in this turn > `_bmad/custom/t3-bmad.user.toml` (`assignee`) > `git config bmad.assignee` > `gh api user -q .login` > `git config user.name` (warn the human to set `git config bmad.assignee` if falling back to full name in a team repo).

Optional project overrides (neither file is required; both sit outside `config*.toml` so `resolve_config.py --check` stays clean):

- **Team defaults (`_bmad/custom/t3-bmad.toml`, committed):**
  - `base_branch` — explicit app PR target branch (overrides `APP_BASE`).
  - `store_branch` — explicit BMad store branch (overrides `STORE_BRANCH`).
  - `default_route` — `"full"` (default), `"auto"`, or `"oneshot"`.
  - `plan_pr_for_hitl` — `false` (default) or `true` (push Checkpoint 1 draft plans for `hitl: true` / `plan_checkpoint` tickets to a `plan/<slug>` PR on the store repo for async peer review).
  - `env_command` — command to provision worktree `.env` for smoke tests (e.g., `op inject -i .env.tpl -o .env`).
  - `reviewers` — optional list of GitHub handles to request on app PRs when not already covered by `CODEOWNERS`.
  - `exclude_from_app_commit` — extra generated/scratch paths to keep out of app commits (in addition to `.env`, `_bmad/custom/*.user.toml`, unrelated lockfiles, and `graphify-out/`).
- **Personal overrides (`_bmad/custom/t3-bmad.user.toml`, gitignored via `*.user.toml`, read from `$MAIN_ROOT` when absent in a worktree):**
  - `assignee` — your GitHub handle.
  - `epics` — optional list of epic slugs/IDs defining your personal orchestrator lane.
  - `env_command` — personal override for worktree `.env` provisioning.

## Store remote and bounded rebase-retry

Stop when `_bmad-output` has no `origin`.

Before every board read:

```bash
git -C _bmad-output fetch origin
git -C _bmad-output pull --ff-only origin "$STORE_BRANCH"
```

Stop if the read fast-forward fails (the local store has unpushed or diverged commits that need inspection).

To publish local store commits (claim, checkpoint, `built`, `done`), use **bounded rebase-retry (max 3 attempts)**:

```bash
for attempt in 1 2 3; do
  if git -C _bmad-output push origin "$STORE_BRANCH"; then
    break
  fi
  if ! git -C _bmad-output pull --rebase origin "$STORE_BRANCH"; then
    git -C _bmad-output rebase --abort
    # Conflict on a claim => same-ticket race: drop claim and move to next ticket.
    # Conflict on a non-claim push => stop and escalate to the human.
    exit 1
  fi
  # If this push is a ticket CLAIM, re-check ownership after a clean rebase:
  # run `tickets.py find <ref>` and verify assignee == <me>; if another dev
  # claimed it, run `git -C _bmad-output reset --hard "origin/$STORE_BRANCH"`,
  # abort this claim, and move to the next unassigned ticket.
  [ "$attempt" -eq 3 ] && exit 1
done
```

- Concurrent developers or workers updating **different** `plan-*.md` files rebase cleanly and succeed automatically.
- True **same-ticket claim races** (merge conflict on that plan file, or post-rebase `find <ref>` showing another `assignee`) abort immediately, reset the local claim commit (`git -C _bmad-output reset --hard "origin/$STORE_BRANCH"`), and let the orchestrator pick the next unassigned ticket.
- If 3 attempts fail without a conflict (persistent contention), stop and report to the human.
- When the session policy blocks direct pushes to `$STORE_BRANCH`, push the same commits on a short-lived branch, open a store pull request, link it, and merge it into `$STORE_BRANCH`. That store pull request is mechanical, not a human checkpoint. `origin/$STORE_BRANCH` is the board either way.

## Parent: claim, then delegate

Do this from the orchestrator. Do not create the worktree with `git worktree` or a checkout command. `delegate_task` with `isolation: "worktree"` creates it.

1. Pull the store (`fetch` + `pull --ff-only`). Inspect the board with `tickets.py next` (confirming `unpinned_after`, `undeclared_after`, `order_conflict`, and `problems` are empty) and resolve the ticket:

```bash
uv run "_bmad/method/scripts/tickets.py" --project-root . find <ref>
```

Stop when `assignee` names someone else (unless the human explicitly asked for a takeover), when `status == "blocked"` or `blocked_at` is set, when `unknown` is non-empty (matching `v7.1+` `tickets.py classify()`), or when `refine` is true and `refined` is false. Respect `epics` lane filtering from `_bmad/custom/t3-bmad.user.toml` if configured.

2. Wait for the app base only when this ticket needs code that is not on it yet. `after` entries must be `done` or in review (`in-review` or `built`, board `state: review`). Each `gated_by` epic must have `status: done` in its epic file (`epic-<slug>.md`). When a prerequisite is only in review, its app commit must already be on `origin/<app-base>`. An unrelated open pull request does not hold the ticket. Before launching a new worktree worker, fast-forward the parent checkout on `<app-base>` so the delegated checkout starts from the latest base commit (and never commit app code in the parent):

```bash
git fetch origin "<app-base>"
git pull --ff-only origin "<app-base>"
```

Halt and ask the human if `--ff-only` fails (for example, due to local uncommitted edits or diverged commits on `<app-base>`).

3. Claim it with `tickets.py mark`. Pass the plan's current status (`draft` when `find` shows `status: ""`) and your resolved `<me>` handle. Calling `mark` without `--blocked` clears any stale `blocked_at`/`blocked_reason`.

```bash
uv run "_bmad/method/scripts/tickets.py" --project-root . mark <ref> <status> --assignee "<me>"
```

Commit that plan file in `_bmad-output` and publish it with the bounded rebase-retry rule above. If the claim loses a race, drop the claim and move on — do not delegate.

4. Call `orchestrator_capabilities` once before the first `delegate_task` in this thread. Inherit the provider and model. Set `target.driverKind` or `target.providerInstanceId`, and `target.model`, only when the user names them. Settings go in `target.options`. An unavailable provider or model stops the launch.

5. `delegate_task` with `isolation: "worktree"` and the default `mode` (`async`). One ticket per call. Include the resolved `<ref>`, `<store-origin>`, `<store-branch>`, `<app-base>`, `<main-root>`, `<me>`, and any active config overrides (`default_route`, `plan_pr_for_hitl`, `env_command`, `reviewers`, `exclude_from_app_commit`) in the worker brief below. Keep `taskId` and `childThreadId`. Do not use `mode: "wait"`, and do not call `task_status` while the child is running. End the turn. T3 wakes this thread when the child finishes or opens a blocking question.

A ticket that already has a running worker or a top-level build thread is resumed there. Do not delegate a second worker for it.

## Worker brief

The worker is a child. It implements directly in step 3 instead of spawning `bmad-build`'s `implementation_handoff` subagent, while still allowing step 4 review subagents (and no other subagents).

- The checkout already exists. Do not create a worktree, switch branches, or check out another commit.
- Clone the store when `_bmad-output/.git` is missing (`output_folder` inside `{project-root}` does not fall back across worktrees, preserving parallel worker isolation). A sandboxed clone fails on `.git`; rerun it outside the sandbox. `HEAD` must equal `origin/<store-branch>`.

```bash
git clone --branch "<store-branch>" "<store-origin>" _bmad-output
```

- Let BMAD `v7.1+` inherit `<main-root>/_bmad/custom/config.user.toml` (and `rules.user.toml`, `<skill>.user.toml`) read-only via git `commondir` (on `v7.2.1+`, `tickets.py` also auto-selects a sole top-level container if `active_initiative` is unset). Do **not** blindly write a worktree-local `_bmad/custom/config.user.toml`, because a local file completely shadows the main checkout's personal settings (`core.models`, `core.capabilities`, `core.tooling`). Verify resolution (e.g., `uv run "_bmad/scripts/resolve_config.py" --project-root . --check` and `uv run "_bmad/method/scripts/tickets.py" --project-root . find <ref>`), and write a worktree-local `_bmad/custom/config.user.toml` **only** if `active_initiative` is unset across multiple containers or points to another initiative:

```toml
[core]
active_initiative = "<initiative-folder>"
```

- For a local smoke test only, provision `.env`: run the configured `env_command` (e.g., `op inject -i .env.tpl -o .env`, `doppler`, `infisical`) if set; otherwise copy `<main-root>/.env` if present. Never commit `.env`, print env values to logs, or paste secrets into the thread. Skip provisioning when this build does not run the app.
- Run installed `bmad-build` for the named ticket. Render its workflow with `--set workflow.route=full` by default (or `default_route` if explicitly configured):

```bash
uv run --no-cache "_bmad/scripts/render_skill.py" --project-root . --skill .agents/skills/bmad-build --set workflow.route=full
```

  Only omit `--set workflow.route=full` when explicitly opting into `oneshot` or `auto` (which skips Checkpoint 1 on small changes). Follow from step 1, implement directly in step 3 instead of spawning `implementation_handoff` (step 4 review subagents remain allowed), and resolve the ticket with `uv run "_bmad/method/scripts/tickets.py" --project-root . find <ref>`. Build from the entry. Do not write a story file and do not run `pull` or `mark`. A plan that is only frontmatter, with `status: draft` and an assignee, is the claim: plan from the entry, initialize `risk` from `find`'s `risk`, keep the `assignee` line whenever the plan is rewritten, and still load same-epic `after` continuity plans and matching `<type>-*/` run folders when `step-01` early-exits on that existing frontmatter-only draft plan.
- `bmad-build` commits locally and never pushes. Do not pull or `mark` the store during the build (`bmad-build` may run `tickets.py note` to leave a note on a later ticket in the same epic).
- **At Checkpoint 1 (Plan PR mode vs direct push):**
  - Default (`plan_pr_for_hitl` is `false` or ticket is not `hitl: true` / `plan_checkpoint`): commit all modified store files in `_bmad-output` and publish to `<store-branch>` using the bounded rebase-retry rule above.
  - Async Plan PR mode (`plan_pr_for_hitl = true` and ticket has `hitl: true` or `plan_checkpoint`, or explicitly requested): commit the draft plan on a short-lived branch `plan/<slug>` in `_bmad-output`, push `plan/<slug>` to `<store-origin>`, open a Plan PR against `<store-branch>`, link it, and end the turn. Do not start app coding until the parent relays approval (and once merged/approved, sync `_bmad-output` back to `origin/<store-branch>` before continuing).
- **At any other human checkpoint (Open Questions, scope split, or halt) or when the plan reaches `built`:** commit and push **all** store files `bmad-build` wrote or updated in `_bmad-output` (the plan file, plus `deferred-work.md` and any `tickets.toml` edits from `tickets.py note` if modified) using bounded rebase-retry.
- **At `built`:** ensure app files are committed on the worktree branch, push that branch, open the pull request against `<app-base>` (requesting configured `reviewers` if set and not covered by `CODEOWNERS`), and link it. Leave `.env`, `_bmad/custom/*.user.toml`, unrelated lockfile edits, `graphify-out/` churn, `exclude_from_app_commit` entries, and local/scratch artifacts out of the app commit.
- **Rebasing when asked (PR merge conflict or overlapping base updates):** do not rebase unprompted while implementing on an independent lane. When the parent sends a rebase instruction via `t3_thread_send`, run `git fetch origin "<app-base>" && git rebase "origin/<app-base>"`, resolve any conflicts, re-run verification, push with `git push --force-with-lease`, and report the new head SHA (plus the PR URL) before ending the turn.
- Then end the turn. Report the plan path, its status, and the pull request URL (app PR or Plan PR) when one exists. Do not wait in the turn for the answer.

## Parent: after the wake

Read the result T3 delivered. Use `t3_thread_read` on `childThreadId` when the summary is not enough.

| What came back | Do |
| --- | --- |
| Plan checkpoint or open questions (in-thread) | Ask the human. Send their answer with `t3_thread_send` to `childThreadId`. Do not approve the plan yourself. |
| Plan PR open (`hitl: true` / `plan_checkpoint`) | Share the Plan PR URL with the human, call `watch_pull_request` on it, and end the turn. Relay review feedback or approval to `childThreadId` via `t3_thread_send`. |
| Blocking question | Ask the human, or answer a mechanical approval that is already granted. The completion still wakes this thread. |
| `blocked`, intent gap, scope split, review halt, or push contention | Ask the human. Send the decision to the child. |
| `built`, app pull request open | Ask the human (or peer reviewer) to review/merge it. `watch_pull_request` on that URL, then end the turn. |
| Peer review comments on watched app PR | Forward actionable review comments to `childThreadId` via `t3_thread_send` (or apply tiny fixes directly) and re-watch after push. |
| Merge conflict on watched app PR (or paused worker needs newly merged base commits on overlapping files) | Send `t3_thread_send` to `childThreadId` to `git fetch origin "<app-base>" && git rebase "origin/<app-base>"`, resolve conflicts, re-run verification, push with `git push --force-with-lease`, and report the new head SHA; keep watching the PR. Do **not** interrupt already-running parallel workers on independent lanes when a sibling PR merges. |
| App pull request merged | Verify `assignee == <me>` (or explicit takeover), fast-forward `<app-base>` (`git fetch origin "<app-base>" && git pull --ff-only origin "<app-base>"`; halt and ask the human if `--ff-only` fails), mark `done`, commit that plan in `_bmad-output`, and push via bounded rebase-retry. |

```bash
git fetch origin "<app-base>"
git pull --ff-only origin "<app-base>"
uv run "_bmad/method/scripts/tickets.py" --project-root . mark <ref> done
```

When all tickets in an epic are `done` and downstream epics are `gated_by` it, confirm with the human before setting `status: done` in that epic's `epic-<slug>.md` file (container status is not set by `tickets.py mark`).

Name the child by the `link` from `delegate_task`.

## Baton pass (timezone / cross-developer handoff)

When handing an in-progress ticket to another developer (or returning it to the pool):

1. **Outgoing dev:** commit WIP app code on the feature branch and push it to `origin`; update the plan in `_bmad-output` with current progress, open items, and the WIP branch name; reassign via `tickets.py mark <ref> <status> --assignee "<next-handle>"` (or `""` to unassign); commit and push `_bmad-output` with bounded rebase-retry.
2. **Incoming dev:** only pick up once assigned to `<me>` (or explicitly instructed by the human). Pull `_bmad-output` and read the plan; fetch the WIP branch from `origin` and continue from that branch rather than re-branching from `<app-base>`.
