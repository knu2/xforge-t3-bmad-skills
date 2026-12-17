---
name: t3-bmad-init
description: >-
  Bootstraps a new or existing T3 Code project with BMAD Method (v7.2+ / v7.1+)
  and a separate Git BMad store (`_bmad-output`). Verifies prerequisites and
  GitHub-handle assignee identity, creates or wires the app and `<project>-bmad`
  repositories, installs BMAD modules, gitignores and clones `_bmad-output`,
  optionally adds `_bmad/custom/t3-bmad*.toml` and the store CI guardrail, and
  hands off to T3 Code's planning and orchestrator threads. Use when starting a
  new T3 + BMAD project or onboarding an existing repo to the `t3-bmad-*`
  workflow.
---

# T3 BMad init

Bootstraps a project directory for **T3 Code + BMAD (`v7.1+`, `v7.2.x` recommended)** with a separate Git BMad store (`_bmad-output`) so `t3-bmad-orchestrator` and `t3-bmad-handoff` work out of the box with zero hardcoded paths.

This skill is **completely environment-agnostic**: it runs in whichever local or linked T3 Code environment (macOS, Linux, or a remote host) the thread is attached to, never assumes a specific machine or home path, and derives all repository paths and remotes dynamically from the active environment.

Every step is **idempotent**: inspect what already exists first and skip anything already configured. Never overwrite existing `_bmad/custom/` files or force-push existing remotes.

Bundled templates live beside this `SKILL.md` in `assets/` (resolve relative to the installed skill directory):
- `assets/t3-bmad.toml` (optional committed team overrides)
- `assets/t3-bmad.user.toml` (optional gitignored personal overrides)
- `assets/bmad-store-guardrail.yml` (reusable GitHub Actions guardrail for `<project>-bmad`)

## Step 1: Verify prerequisites and identity

Check the machine environment before making changes:

```bash
uv --version
node -v          # Node.js 22+ required for `npx bmad-method`
git --version
gh auth status
```

Stop and tell the human if `uv`, Node.js 22+, `git`, or authenticated `gh` is missing.

Verify standardized assignee identity (GitHub handle preferred for multi-dev ownership):

```bash
ASSIGNEE="$(git config bmad.assignee || true)"
if [ -z "$ASSIGNEE" ]; then
  GH_LOGIN="$(gh api user -q .login 2>/dev/null || true)"
  if [ -n "$GH_LOGIN" ]; then
    git config --global bmad.assignee "$GH_LOGIN"
  fi
fi
```

Verify the companion global skills `t3-bmad-orchestrator` and `t3-bmad-handoff` are installed in the active environment (e.g., `~/.agents/skills/t3-bmad-*` or the harness's global skills directory). If missing on this machine, install them with:

```bash
npx skills add https://github.com/knu2/xforge-t3-bmad-skills.git --global --skill '*' --copy -y
```
*(Pass `--copy` so Antigravity gets real files instead of symlinks into `~/.agents/skills/`, which Antigravity's `read_file` boundary blocks. Use `git@github.com:knu2/xforge-t3-bmad-skills.git` if this machine authenticates over SSH.)*

## Step 2: Confirm project and repository layout

Inspect the current working directory (`git rev-parse --show-toplevel`, `git remote -v`, `ls -la`) and determine:

1. **App repository:** `<org>/<project>` (existing remote or new repo to create; default branch `main` unless specified) and local checkout path. If the user omits `<org>/<project>` or passes literal placeholder text, propose `<gh-login>/<basename-of-cwd>` (e.g., `$(gh api user -q .login)/$(basename "$PWD")`) and confirm with the user before creating any remote repository.
2. **BMad store repository:** `<org>/<project>-bmad` (private by default). Ask only if the org/repo name or visibility isn't obvious from the app repo or the user's request.
3. **BMAD modules:** default to `method` (which always includes `core-tools`); ask or honor any extra modules requested (e.g., `tea`, `founder`, `creative`, `toolsmith`).
4. **Agent tools (`--tools`):** default to `antigravity,claude-code,codex,cursor` (covering `.agents/skills` and `.claude/skills` for T3 Code harnesses), or honor what the user prefers.
5. **Optional extras:** whether to install the `<project>-bmad` CI guardrail (`bmad-store-guardrail.yml`) and whether to create `_bmad/custom/t3-bmad.toml` (only needed if setting non-default `base_branch`, `plan_pr_for_hitl = true`, `env_command`, or `reviewers`) or `_bmad/custom/t3-bmad.user.toml` (personal `epics` lane).

## Step 3: Create or wire the two Git repositories

### App repository
- If the local directory is not yet a git repository, initialize it on `main`:
  ```bash
  git init -b main
  ```
- If `origin` is missing and the user wants a new GitHub repo created:
  ```bash
  gh repo create "<org>/<project>" --private --source=. --remote=origin
  ```
  (Use `--public` only when requested.)

### Separate BMad store repository (`<org>/<project>-bmad`)
- Check whether `<org>/<project>-bmad` already exists (`gh repo view "<org>/<project>-bmad"`).
- If it does **not** exist, create it as a **private** repo with an initial commit on `main` (`--add-readme`) so `origin/main` exists immediately:
  ```bash
  gh repo create "<org>/<project>-bmad" --private --add-readme \
    --description "BMad planning and ticket store for <org>/<project>"
  ```
- If it exists but is completely empty (no commits / no default branch), initialize a `README.md` commit on `main` and push it so workers can clone `origin/main` cleanly.

## Step 4: Install BMAD (`v7.2+`) and wire `_bmad-output`

Run from the app repository root:

1. **Install BMAD modules** (skip if `_bmad/method/scripts/tickets.py` is already present unless the user asked to upgrade via `npx bmad-method update`):
   ```bash
   npx --yes bmad-method install -m method -t antigravity,claude-code,codex,cursor -y
   ```
   Include any extra requested modules in `-m` (e.g. `-m method,tea`).
   *(Fallback if `npx bmad-method` is unavailable: `npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'` and `npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'`, then run the `bmad` skill to finish setup.)*

2. **Gitignore `_bmad-output/` in the app repo** (append only if not already ignored):
   ```bash
   grep -qxF '_bmad-output/' .gitignore 2>/dev/null || printf '\n# Separate Git BMad store\n_bmad-output/\n' >> .gitignore
   ```

3. **Clone the BMad store into `_bmad-output`** (if `_bmad-output/.git` is missing — uses `gh repo clone` so the machine's configured GitHub protocol, HTTPS or SSH, is honored automatically):
   ```bash
   gh repo clone "<org>/<project>-bmad" _bmad-output
   ```
   Verify `git -C _bmad-output rev-parse --abbrev-ref --symbolic-full-name '@{u}'` resolves to `origin/<store-branch>`.

4. **Validate BMAD config & dynamic discovery:**
   ```bash
   uv run "_bmad/scripts/resolve_config.py" --project-root . --check
   ```
   Confirm `git check-ignore -q _bmad-output` exits `0`.

5. **Optional team/personal `t3-bmad` config:**
   - Copy `assets/t3-bmad.toml` → `_bmad/custom/t3-bmad.toml` only when the user wants non-default team settings (e.g., `plan_pr_for_hitl = true`, `env_command`, `reviewers`, or non-default `base_branch`). Otherwise omit it and let `t3-bmad-handoff` derive everything dynamically.
   - Copy `assets/t3-bmad.user.toml` → `_bmad/custom/t3-bmad.user.toml` (gitignored by `_bmad/custom/.gitignore`'s `*.user.toml`) only if the user wants a personal `epics` lane or custom `assignee`/`env_command`.

6. **Optional `<project>-bmad` CI guardrail:**
   - Copy `assets/bmad-store-guardrail.yml` → `_bmad-output/.github/workflows/bmad-store-guardrail.yml`.
   - Commit and push to `<org>/<project>-bmad`.
   - Set the required repo variable on the store repo:
     ```bash
     gh variable set APP_REPO --repo "<org>/<project>-bmad" --body "<org>/<project>"
     ```
   - If `<org>/<project>` is private, remind the human to add secret `APP_REPO_TOKEN` (a fine-grained PAT or GitHub App token with `contents: read` on `<org>/<project>`) on `<org>/<project>-bmad` so CI can sparse-checkout `_bmad/`.

7. **Commit and push the app repository setup:**
   - Review `git status` to ensure `_bmad-output/`, `.env`, and `_bmad/custom/*.user.toml` are **not** staged.
   - Commit `.gitignore`, `_bmad/`, `.agents/` (and `.claude/` if generated) with a clear message (e.g. `chore: install BMAD and wire separate BMad store`) and push to `origin/<base-branch>` (confirm before pushing if the app repo already had unrelated history/branch protections).

## Step 5: Hand off to T3 Code (two-thread workflow)

Report what was created and verified (repo URLs, installed BMAD version, store tracking branch, `bmad.assignee`, guardrail status), and give the human the exact next steps in T3 Code:

1. **Add the app repo folder as a Project in T3 Code** (if not already open in T3 Code).
2. **Thread 1 — Planning (`bmad`, project root):** Run the `bmad` skill to finish project orientation (`_bmad/custom/config.user.toml`), clarify/plan (Brief → PRD → Architecture/UX), and have Sofia (`bmad-agent-po`) create the initiative, epics, and `tickets/tickets.toml` tree inside `_bmad-output/`. Commit and push `_bmad-output`.
3. **Thread 2 — Build Orchestrator (`t3-bmad-orchestrator`, project root on `<base-branch>`):** Start a dedicated orchestrator thread following `t3-bmad-orchestrator` and `t3-bmad-handoff` to claim unassigned `ready_to_start` tickets and launch parallel async worktree build workers.
