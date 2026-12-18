---
name: t3-bmad-orchestrator
description: >-
  Runs a shared BMad board by delegating each build in a single- or
  multi-developer workflow. Enforces assignee ownership, claims ready tickets
  with rebase-retry locking, starts one async worktree worker per ticket, and
  asks the human only to approve a plan, answer a halt, or merge the app pull
  request. The worker's completion wakes this thread. Use when orchestrating
  BMad builds or deciding which ticket to resume, settle, hand off, or start.
---

# T3 BMad orchestrator

This thread runs the board. It does not implement a ticket. Follow the installed `t3-bmad-handoff` skill for dynamic project discovery, identity resolution, store rebase-retry publishing, claiming, and the worker brief.

A build is a `delegate_task` with `isolation: "worktree"` and the default async mode. T3 wakes this thread when that worker finishes or opens a blocking question. Do not poll with `task_status`, and do not use `mode: "wait"`.

## Ask the human only for these

1. **Plan approval and open questions.** Checkpoint 1 applies by default when workers render `bmad-build` with `--set workflow.route=full` (whereas an explicit `oneshot`/`auto` route without open questions skips Checkpoint 1 and wakes directly at `built`). When the worker stops at Checkpoint 1, or the plan has an `## Open Questions` section, show the plan path, the intent, the plan's `risk`, and the questions. Send the answer to `childThreadId` with `t3_thread_send`. Do not choose "Approve and continue" yourself.
   - **Async Plan PRs (`hitl: true`).** When `_bmad/custom/t3-bmad.toml` enables `plan_pr_for_hitl = true` (or the human asks for a Plan PR) and the ticket has `hitl: true` or `plan_checkpoint`, the worker pushes the draft plan to `plan/<slug>` on the BMad store repo and opens a Plan PR. Share the Plan PR URL, call `watch_pull_request` on it, and end the turn. Relay review feedback or approval back to `childThreadId` via `t3_thread_send`.
2. **A halt the build cannot leave.** `blocked`, an intent gap, a multi-goal or scope split, a review loop that stopped, a failing check, or store push contention that exhausted retries. Show the reason. Send the decision to the child.
3. **Merging the app pull request (and peer review).** The worker opens and links the app pull request. Tell the human the URL, call `watch_pull_request`, and end the turn. Do not merge it. If a teammate leaves review feedback while watching, relay actionable review comments to `childThreadId` with `t3_thread_send` (or handle tiny fixes yourself per T3 rules) and re-watch after the update. If `watch_pull_request` wakes on a merge conflict (or a paused worker needs newly merged base commits on overlapping files), send `t3_thread_send` to `childThreadId` to fetch and rebase onto `origin/<app-base>`, resolve conflicts, re-run verification, push with `git push --force-with-lease`, and report the new head SHA while you keep watching the PR.

Anything else, do without asking. After the app pull request is merged, fast-forward the parent checkout on `<app-base>` (`git fetch origin "<app-base>" && git pull --ff-only origin "<app-base>"`; halt and ask the human if `--ff-only` fails), mark the ticket `done`, commit that plan, and push the store using bounded rebase-retry. That is the acceptance. Do not ask a second time. When the final ticket of an epic finishes and downstream epics are `gated_by` it, ask the human before editing that epic file (`epic-<slug>.md`) to `status: done` so gated epics can start.

## Ownership and one shared board

Resolve your standardized assignee handle (`<me>`) once per session via `t3-bmad-handoff` (GitHub handle preferred: explicit user override, `_bmad/custom/t3-bmad.user.toml`, `git config bmad.assignee`, `gh api user -q .login`, else `git config user.name`).

Partition tickets strictly:

- **Claimable:** `assignee` is empty, the ticket is in `ready_to_start`, `status != "blocked"`, `blocked_at` is empty, `unknown` is empty (matching BMAD `v7.1+` `tickets.py classify()`), it does not still need refine (`refine` is not true with `refined` false), and it falls inside the developer's configured lane/epics (if `epics` is set in `_bmad/custom/t3-bmad.user.toml` or named by the human).
- **Manageable (mine):** `assignee == <me>`. Resume, answer checkpoints, watch PRs, mark `done` on merge, and settle threads only for these tickets.
- **Teammate-owned (`assignee != ""` and `assignee != <me>`):** strictly read-only. Never claim, resume, modify, watch, or mark `done` a teammate's ticket unless the human explicitly asks to take it over (baton pass).

Pull the store before every board read. The parent pushes the claim and the `done` mark; the worker commits and pushes all store files `bmad-build` wrote or updated (the plan, plus `deferred-work.md` and any `tickets.toml` edits from `tickets.py note` if modified) at checkpoints and at `built`. Publish all store commits via `t3-bmad-handoff`'s bounded rebase-retry (max 3 attempts). On a claim race (rebase conflict on that plan file, or post-rebase `find` now showing another `assignee`), drop the local claim commit, refresh the board, and move to the next unassigned ticket.

`tickets.py next` still lists assigned tickets. Always verify `assignee` with `tickets.py find <ref>` before claiming or resuming.

Before delegating, search existing threads and this thread's `taskId`s. A ticket already in a worker, or in a top-level build thread, stays there. Do not start another worker for it.

Prerequisites and tree checks (including the `v7.1+` `tickets/` subfolder layout) follow `t3-bmad-handoff`. Several eligible tickets can start together, each its own `delegate_task`, and then this turn ends.

Call `orchestrator_capabilities` once before the first `delegate_task`. Inherit the provider and model unless the user names one. An unavailable choice stops that launch.

## After a wake

Use the delivered result. Read the child with `t3_thread_read` when the summary lacks the plan path, status, or pull request URL. Then follow `t3-bmad-handoff`'s wake table.

A worker that is still implementing does not need a message from this thread — do **not** interrupt already-running parallel workers on independent lanes to rebase whenever a sibling PR merges. End the turn and wait for each worker's next wake (or a `watch_pull_request` merge-conflict wake).

When the ticket is `done` and its pull request is merged, settle that child with `t3_thread_organize` `action: settle`. A top-level build thread that finished the same way is settled too. Leave a thread that is waiting on the human unsettled.

Name every thread by its `link`.

## Project discovery

Do not hardcode project paths, branches, initiatives, or store URLs. Derive them dynamically from the active git repository and `_bmad-output` using `t3-bmad-handoff`, honoring optional team overrides in `_bmad/custom/t3-bmad.toml` and personal overrides in `_bmad/custom/t3-bmad.user.toml`. For bootstrapping a new project, use `t3-bmad-init`.
