# Starting a New T3 Code Project with BMAD (`v7.2+`)

This guide walks through bootstrapping a new (or existing) repository for **T3 Code + BMAD (`v7.1+`, `v7.2.x` recommended)** using a separate Git BMad store (`_bmad-output`) and the `t3-bmad-*` skills.

All three skills are **environment-agnostic** — they work identically on macOS, Linux, or any linked T3 Code environment with zero hardcoded hostnames or paths. Always install the skills on the specific machine/environment where you want your threads to run, and select that environment when opening your project in T3 Code.

---

## Fast Path: Use the `t3-bmad-init` Skill

On the machine where you want to build (e.g., your laptop locally or a remote linked host), install the `t3-bmad-*` skills globally once:

```bash
# Use `--copy` so Antigravity receives real files (Antigravity blocks `read_file` on symlinks into `~/.agents/skills/`)
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y
# Or over SSH:
# npx skills add git@github.com:knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y
```

In T3 Code, select that environment (e.g., your local machine), open your new or existing project directory, and ask the agent (replacing `my-org/my-app` with your GitHub owner and repo name, or omitting it to infer from the folder name):

> "Use `t3-bmad-init` to bootstrap this project (`my-org/my-app`) with BMAD and a private `my-org/my-app-bmad` store repo (plus the CI guardrail)."

> **Note for T3 Code + Antigravity:** Antigravity's security boundary denies `read_file` on paths that resolve through a symlink into `~/.agents/skills/`. Passing `--copy` installs real files for detected agents; if T3 Code's Antigravity runtime created symlinks under `~/.t3/userdata/providers/antigravity/*/config/skills/t3-bmad-*` pointing to `~/.agents/skills/`, replace those symlinks with real copies via `cp -RL ~/.agents/skills/t3-bmad-*` (or run the thread on Claude Code / Codex).

`t3-bmad-init` automates Steps 1–4 below idempotently (using its bundled templates in `skills/t3-bmad-init/assets/`), verifies `resolve_config.py --check`, and hands off to Step 5.

---

## Manual Walkthrough (Steps 1–5)

### Step 1 — One-time machine setup

Ensure `uv`, Node.js 22+, `git`, and authenticated `gh` are installed, then set your standardized GitHub handle and install the global `t3-bmad-*` skills:

```bash
git config --global bmad.assignee "$(gh api user -q .login)"
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y
```

### Step 2 — Create the two GitHub repositories

1. **App repository:** `<org>/<project>` (default branch `main`)
2. **BMad store repository:** `<org>/<project>-bmad` (private, initialized with a commit on `main` so `origin/main` exists immediately):

```bash
gh repo create "<org>/<project>" --private --add-readme
gh repo create "<org>/<project>-bmad" --private --add-readme \
  --description "BMad planning and ticket store for <org>/<project>"
git clone "https://github.com/<org>/<project>.git"
cd "<project>"
```

### Step 3 — Install BMAD (`v7.2+`) and wire `_bmad-output`

From the app repository root:

```bash
# 1. Install BMAD (Core Tools + Method; add extra modules like `,tea` if desired)
npx --yes bmad-method install -m method -t antigravity,claude-code,codex,cursor -y

# 2. Gitignore the separate BMad store inside the app repo
printf '\n# Separate Git BMad store\n_bmad-output/\n' >> .gitignore

# 3. Clone the BMad store into `_bmad-output` (honors your machine's gh HTTPS/SSH config)
gh repo clone "<org>/<project>-bmad" _bmad-output

# 4. Validate BMAD config
uv run "_bmad/scripts/resolve_config.py" --project-root . --check

# 5. Commit BMAD tooling + .gitignore to the app repo and push
git add .gitignore _bmad .agents .claude 2>/dev/null || git add .gitignore _bmad .agents
git commit -m "chore: install BMAD and wire separate BMad store"
git push origin main
```

### Step 4 — Optional team config & BMad store CI guardrail

Everything works out of the box with dynamic discovery. Add these only as needed:

- **Team overrides (committed):** Copy [`templates/t3-bmad.toml`](../templates/t3-bmad.toml) → `_bmad/custom/t3-bmad.toml` to configure `base_branch`, `plan_pr_for_hitl = true`, `env_command`, or default `reviewers`.
- **Personal lane overrides (gitignored via `*.user.toml`):** Copy [`templates/t3-bmad.user.toml`](../templates/t3-bmad.user.toml) → `_bmad/custom/t3-bmad.user.toml` to restrict your orchestrator to specific `epics` or override `assignee`/`env_command`.
- **Store CI guardrail (`tickets.py status`, `next`, and `v7.2+` `trace` + optional webhooks):**
  1. Copy [`templates/github-actions/bmad-store-guardrail.yml`](../templates/github-actions/bmad-store-guardrail.yml) → `_bmad-output/.github/workflows/bmad-store-guardrail.yml`, commit, and push `_bmad-output`.
  2. Set repo variable `APP_REPO` on `<org>/<project>-bmad`:
     ```bash
     gh variable set APP_REPO --repo "<org>/<project>-bmad" --body "<org>/<project>"
     ```
  3. If `<org>/<project>` is private, add secret `APP_REPO_TOKEN` (fine-grained PAT or GitHub App token with `contents: read` on `<org>/<project>`) on `<org>/<project>-bmad`.
  4. Optional: set `BMAD_STRICT_TRACE=true` (on BMAD `v7.2+`) to enforce clean `tickets.py trace` coverage, and/or `BMAD_WEBHOOK_URL` for `blocked`/`built` transition alerts.

### Step 5 — Run the two-thread workflow in T3 Code

1. Add your local app repo directory as a **Project** in T3 Code.
2. **Thread 1 — Planning & Refinement (`bmad`, project root):**
   - Run the `bmad` skill (Chief of Staff) to finish project orientation (`_bmad/custom/config.user.toml`), clarify/plan (Brief → PRD → Architecture/UX), and have Sofia (`bmad-agent-po`) slice the initiative into epics and `tickets/tickets.toml` inside `_bmad-output/`.
   - Commit and push `_bmad-output/`.
3. **Thread 2 — Build Orchestrator (`t3-bmad-orchestrator`, project root on `main`):**
   - Keep this thread on your base branch (`main`) and never commit app code directly in it.
   - Prompt it to run the board with `t3-bmad-orchestrator` and `t3-bmad-handoff`.
   - It will dynamically discover the repo root, store remote/branch, and your GitHub handle, claim unassigned `ready_to_start` tickets, spawn parallel async worktree build workers, wake you only for Checkpoint 1 / halts / PR merge, mark merged tickets `done`, and settle completed child threads.

---

## Joining an Existing Project as a Teammate

When another developer joins a repo already bootstrapped with `t3-bmad-init`:

```bash
# 1. Standardize your GitHub handle once per machine
git config --global bmad.assignee "$(gh api user -q .login)"
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y

# 2. Clone the app repo and the separate BMad store
git clone "https://github.com/<org>/<project>.git"
cd "<project>"
git clone "https://github.com/<org>/<project>-bmad.git" _bmad-output

# 3. Optionally configure your active initiative and personal epic lane
#    - _bmad/custom/config.user.toml  (core.active_initiative = "initiative-...")
#    - _bmad/custom/t3-bmad.user.toml (optional `epics = [...]` lane filter)
```

Then open the project in T3 Code and start your own `t3-bmad-orchestrator` thread — strict ownership filtering and bounded rebase-retry locking keep teammates safely coordinated on the shared board.
