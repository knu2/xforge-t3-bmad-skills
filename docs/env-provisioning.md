# Worktree `.env` Provisioning for Smoke Tests

Delegated T3 Code build workers run in isolated git worktrees (`isolation: "worktree"`). Because `.env` files are gitignored, a new worktree starts **without** `.env`.

Most builds only run unit tests and typechecks and **do not need `.env` at all** — workers should skip provisioning unless the ticket requires running the app or an integration smoke test.

## Security Rules

- **Never commit `.env`** or any file containing resolved secret values.
- **Never print secret values** to terminal output, logs, plan files, or T3 threads.
- **Prefer ephemeral secret injection** (`op run`, `doppler run`, `infisical run`) over writing plaintext `.env` files to disk whenever the test command supports it.
- Use **non-production / development-scoped** credentials only for worktree smoke tests.

---

## Configuring `env_command`

Configure a team default in committed **`_bmad/custom/t3-bmad.toml`**:

```toml
# Team-standard command run inside a worktree only when a smoke test needs .env
env_command = "op inject -i .env.tpl -o .env"
```

Individual developers who use a different secret manager or local setup can override it in gitignored **`_bmad/custom/t3-bmad.user.toml`**:

```toml
env_command = "doppler secrets download --no-file --format env > .env"
```

If `env_command` is unset, `t3-bmad-handoff` falls back to copying `$MAIN_ROOT/.env` into the worktree (only when a smoke test runs the app).

---

## Recommended Secret-Injection Patterns

### 1. 1Password CLI (`op`)

Commit a template `.env.tpl` (containing only `op://` secret references, never raw values):

```dotenv
DATABASE_URL=op://Dev-Team/App-Local-DB/connection-string
STRIPE_TEST_KEY=op://Dev-Team/Stripe-Sandbox/secret-key
```

- **Ephemeral execution (best — no `.env` on disk):**
  ```bash
  op run --env-file=.env.tpl -- npm test
  ```
- **Materialize `.env` for the worktree:**
  ```bash
  op inject -i .env.tpl -o .env
  ```
  Set `env_command = "op inject -i .env.tpl -o .env"` in `_bmad/custom/t3-bmad.toml`.

### 2. Doppler

- **Ephemeral execution (best):**
  ```bash
  doppler run -- npm test
  ```
- **Materialize `.env` for the worktree:**
  ```bash
  doppler secrets download --no-file --format env > .env
  ```
  Set `env_command = "doppler secrets download --no-file --format env > .env"` in `_bmad/custom/t3-bmad.toml`.

### 3. Infisical

- **Ephemeral execution (best):**
  ```bash
  infisical run --env=dev -- npm test
  ```
- **Materialize `.env` for the worktree:**
  ```bash
  infisical export --env=dev --format=dotenv > .env
  ```
  Set `env_command = "infisical export --env=dev --format=dotenv > .env"` in `_bmad/custom/t3-bmad.toml`.

### 4. Local Main-Checkout Copy (Fallback)

When a project does not yet use a secret manager, keep `.env` in the main checkout only. When a worker needs it for a smoke test, it copies from the dynamically resolved `$MAIN_ROOT`:

```bash
MAIN_ROOT="$(cd "$(git rev-parse --git-common-dir)/.." && pwd -P)"
[ -f "$MAIN_ROOT/.env" ] && cp "$MAIN_ROOT/.env" ./.env
```

Always verify `.env` is listed in `.gitignore` and excluded before committing app changes.
