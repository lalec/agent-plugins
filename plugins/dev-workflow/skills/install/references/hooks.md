# Install — Phase 3b: hooks, governed-paths.conf, settings.json, the scheduled standing mission, allowance

> Paths of the form `../../shared/<file>` are relative to the install skill's directory (`plugins/dev-workflow/skills/install/`), i.e. the plugin's `shared/`.

Read `tpl-skill-guard.md` for all templates.

**Step 1 — Create `governed-paths.conf`**

Create `.claude/hooks/governed-paths.conf` from the template in `tpl-skill-guard.md § governed-paths.conf`, substituting:
- `<GOVERNED_ROOTS>` → ERE alternation of the paths from `CATEGORY_MAP` belonging to **Frontend, Backend, Database/storage, Auth, Observability, and Third-party SDK** categories (see `tpl-skill-guard.md § How to generate` for an example). **Never use extension globs** (e.g. `.*\.(html|css|js)$`) — these match files outside the project directory (such as `/tmp/`), defeating the guard. Root-level files like `index.html` are owned via explicit `PATH_MAP` entries, not via `GOVERNED_ROOTS`.
- `<DEPLOY_PATHS>` → ERE alternation of **every path from `CATEGORY_MAP` belonging to IaC, CI/CD, Build tooling, or Deployment scripts/config** (see `tpl-skill-guard.md § How to generate` for an example). Independent of `PATH_MAP` ownership — a path can be in `DEPLOY_PATHS` AND owned by a non-deploy skill (a deployment config file may live under the backend skill's ownership and still belong in `DEPLOY_PATHS`; both are correct). Drift watching and ownership are separate concerns. Set to `''` only if no IaC/CI/CD/Build/Deployment categories were discovered — `ref-sync-check.sh` then silently skips the deploy-drift check.
- `<PATH_MAP_ENTRIES>` → one `'PATTERN:SKILL'` entry per confirmed domain skill **plus** one entry for `<PREFIX>-deploy` covering the IaC/CI/CD/Build/Deployment paths from `CATEGORY_MAP` (omit the `<PREFIX>-deploy` entry only when no such categories were discovered). Standard catch-alls go at the end (see `tpl-skill-guard.md § How to generate governed-paths.conf`).
- `<SKILL_SELF_OWNERSHIP_ENTRIES>` → one `'^\.claude/skills/<PREFIX>-<name>/:<PREFIX>-<name>'` entry per installed skill (all lifecycle + domain skills from this run), placed before the `.claude/skills/` catch-all.
- `<REF_WATCH>` → ERE alternation of reference-worthy source paths derived from `CATEGORY_MAP` (Backend route/handler dirs, schema/model files, Auth paths). Set `''` when nothing clearly reference-worthy is identifiable.
- `<UNATTENDED_DENY>` → the `DEPLOY_PATHS` value plus the Auth category's paths from `CATEGORY_MAP` (and a discovered migrations directory), as `tpl-skill-guard.md` describes; `DEPLOY_PATHS` alone when auth paths are unknown, stated as such.
- `<COPY_PATHS>` → the Frontend category's paths from `CATEGORY_MAP` when `<PREFIX>-design` was created; `''` otherwise.
- `<CLOUD_SETUP>` → derived per `tpl-skill-guard.md § How to generate governed-paths.conf` (the `CLOUD_SETUP` rule), one quoted command per entry. Report it as a Status row; it first runs in the project's first cloud session, so report it as not run.
- `<PAID_USAGE_CMD>`, `<PAID_DAILY_CAP>`, `<PAID_COMMANDS>`, `<PAID_FULL_FORMS>` → derived per `tpl-skill-guard.md § How to generate governed-paths.conf` (the `PAID_*` rule) — never asked. Report each derived value as a Status row in the install report.

This is the **only** file that should contain path→skill mappings. Do not duplicate patterns in hook scripts.

**Step 2 — Create hook scripts**

Create all 18 hooks from their templates in `tpl-skill-guard.md`. Substitute `<PREFIX>` throughout:

| Hook | Template section |
|---|---|
| `skill-guard.sh` | § skill-guard.sh |
| `path-coverage-check.sh` | § path-coverage-check.sh |
| `dependency-guard.sh` | § dependency-guard.sh |
| `package-edit-guard.sh` | § package-edit-guard.sh |
| `pre-handoff-check.sh` | § pre-handoff-check.sh |
| `close-out-gate.sh` | § close-out-gate.sh |
| `security-gate.sh` | § security-gate.sh |
| `ref-sync-check.sh` | § ref-sync-check.sh |
| `skill-mark.sh` | § skill-mark.sh |
| `post-commit.sh` | § post-commit.sh |
| `agent-mark.sh` | § agent-mark.sh |
| `pilot-cleanup.sh` | § pilot-cleanup.sh |
| `limit-mark.sh` | § limit-mark.sh |
| `pilot-continue.sh` | § pilot-continue.sh |
| `cloud-start.sh` | § cloud-start.sh |
| `scan-due.sh` | § scan-due.sh |
| `precompact-handover.sh` | § precompact-handover.sh |
| `paid-meter.sh` | § paid-meter.sh |

Also create `push-match.sh` from § push-match.sh — not a hook and not executable: the two push gates source it.

For `pre-handoff-check.sh`, also substitute `<LINT_CMD>` and `<TYPECHECK_CMD>` with the commands discovered in Phase 1, and `<LINT_SCOPE>`/`<TYPECHECK_SCOPE>` with the directory each one checks — one scoped block per component check, and only checks that pass with no server running (the template's **Self-contained rule**) — following the **Bare-shell rule** in `tpl-skill-guard.md § pre-handoff-check.sh`: the hook runs without the project's activated environment, so a bare interpreter/tool command (`ruff check .`, `python -m ruff`, `eslint .`, `tsc`) that works in a terminal will silently fail the gate. Substitute an env-launcher (`uv run …`, `poetry run …`, `pnpm exec …`, `npx --no-install …`) or an absolute project-env path (`.venv/bin/…`, `node_modules/.bin/…`); when the interpreter path itself may or may not exist, resolve it defensively at the top of the hook (the venv-fallback snippet in the template Note). If no lint/typecheck command was discovered, leave the `<fill in>` stub and tell the user. A command counts as *discovered* only if it **verifiably resolves** — the `lint` script exists under `scripts` in `package.json`, or the linter is an installed dependency; a conventional-but-unwired `npm run lint` errors on every run, so stub it rather than substitute it.

Make all 18 executable:
```bash
chmod +x .claude/hooks/skill-guard.sh
chmod +x .claude/hooks/path-coverage-check.sh
chmod +x .claude/hooks/dependency-guard.sh
chmod +x .claude/hooks/package-edit-guard.sh
chmod +x .claude/hooks/pre-handoff-check.sh
chmod +x .claude/hooks/close-out-gate.sh
chmod +x .claude/hooks/security-gate.sh
chmod +x .claude/hooks/ref-sync-check.sh
chmod +x .claude/hooks/skill-mark.sh
chmod +x .claude/hooks/post-commit.sh
chmod +x .claude/hooks/agent-mark.sh
chmod +x .claude/hooks/pilot-cleanup.sh
chmod +x .claude/hooks/limit-mark.sh
chmod +x .claude/hooks/pilot-continue.sh
chmod +x .claude/hooks/cloud-start.sh
chmod +x .claude/hooks/scan-due.sh
chmod +x .claude/hooks/precompact-handover.sh
chmod +x .claude/hooks/paid-meter.sh
```

**Step 3 — Wire `settings.json`**

Use `tpl-skill-guard.md § settings.json`. If the file does not exist, create it from the template. If it already exists, merge the `hooks` key — add all hook entries without removing unrelated settings. Do not tell the user to wire hooks manually; write the file in this step.

Then use the `srun:setup` skill. It gives `.srun.json` a `namespace` from the repo folder name (creating the file when there is none), so this project's secrets never share a store entry with another project's same-named ones, and writes `CLAUDE.md § Secrets`; show the lines it printed. The secrets hooks need no wiring here — they ship with the srun plugin. If the skill is not available (the srun plugin arrived with this install and loads in the next session), finish the install and list `/srun:setup` under the user's next steps.

**Step 4 — The standing mission on a schedule (nothing to install)**

`.claude/loop.md` is already written (Phase 2), so a bare `/loop 30m` in any session of this project runs `/pilot --max-tasks 1` every half hour — the attended form. For the form that needs no open session, tell the user, do not do it: in Claude Code Desktop open **Routines → New routine → Local**, folder = this repo, instructions `/pilot --max-tasks 1`, schedule hourly, permission mode as they prefer. It fires only while the app is open and the machine is awake, and it never creates a session this workflow did not ask for — the plugin schedules nothing itself, by design. There is no launchd job, no background process and no dollar cap to configure: the run's own `--budget` and allowance read bound what one firing may spend.

**Step 5 — Let a run see its remaining allowance (opt-in, writes outside the repo)**

Claude Code publishes the account's live allowance — percent of the 5-hour window used, percent of the week, and when each resets — to exactly **one** place: the status-line command's stdin. No hook receives it and no endpoint serves it, so a run cannot know how much is left unless something copies the figures out. Without this, `/pilot` reports `allowance: unknown` forever and its per-task stop never fires; the mission then starts work it cannot finish and dies mid-task, which is what happened on a real 10-item run (6h43m idle after the limit had already lifted).

Check first: read `~/.claude/settings.json`. If its `statusLine.command` already contains `usage-snapshot.sh`, the wiring is done — re-copy `../../shared/usage-snapshot.sh` over `~/.claude/usage-snapshot.sh` only if the two differ, say which, and skip the rest.

Otherwise ask once, with `AskUserQuestion`: "Let runs read your remaining Claude allowance? — copies the figures your status line already receives to a file `/pilot` reads before starting work. Your status-line script is not edited; one settings line wraps it, and deleting that line undoes it." Options: `Yes — wire it (Recommended)` / `No — print it and I'll do it myself`.

On yes:
1. Copy `../../shared/usage-snapshot.sh` **verbatim** to `~/.claude/usage-snapshot.sh` (no substitution — it is account-scoped, not project-scoped, and stays byte-identical everywhere).
2. Edit `~/.claude/settings.json`: take the existing `statusLine.command` string, if any, and set the command to `bash ~/.claude/usage-snapshot.sh <the old command>`; leave `type` as it was; set `refreshInterval` to `60` if absent. When there is no `statusLine` at all, write the wrapper with no wrapped command — it is then a pure tee and prints nothing.
3. Read the file back and show the resulting `statusLine` block.
4. Verify both directions: the write side by confirming a file appears under `~/.claude/usage/` named for a session id once a status line has rendered, and the read side with `bash ~/.claude/usage-snapshot.sh --read`. On a session that has not yet had an API response the read correctly prints `unknown` — that is the right answer, not a failure.

On no, print the copy command and the exact settings block so the user can paste it.

**`refreshInterval` is not optional.** The status line is event-driven and goes quiet exactly while a mission runs, because the main session sits still waiting on background subagents. Without the timer the figures freeze at whatever they said when the mission began, and every number the run reports afterwards is a stale claim presented as a fresh one.

**One file per session is also not optional, and the reason is worth knowing.** A first version wrote one shared path. On a machine running 12 concurrent sessions — each re-rendering every 60 s — that file flipped between 46% and 7% for the same window four seconds apart, and published a missing window under a timestamp zero seconds old. A mission read it, reversed its own correct decision to stop, ran into the limit, and had a subagent killed mid-write against production. The script now writes `~/.claude/usage/<session id>.json` and `--read` reconciles them; **every caller must use `--read`** and never open those files, or it is reading one arbitrary session again.

Never write this without asking — apart from the security tools, it is the only thing in this install that touches anything outside the repo, and the tools are the decided exception: the user chose that a missing default scanner installs itself (`tpl-lifecycle.md § tosk-review`, Default tools), so that step asks nothing. Never run this step from a non-interactive session. It is machine-scoped, so a second project's install finds it already wired and skips.

**Step 6 — Let a long run compact itself at a task boundary**

`/pilot` reads its own context use at every task boundary (the snapshot from Step 5 tees it), writes a handover at 30% and refreshes it at every boundary after. The project's `settings.json` carries `"autoCompactWindow": 450000` — `90000` when this session's model has a 200K window, because a window larger than the model's falls back to the model's own, where compaction starts above the 80% at which the gate lets it through (`§ settings.json`) — so nobody types `/autocompact`, and inside a run `precompact-handover.sh` holds each automatic compaction until that handover is newer than the last agent dispatch — the compaction lands at a task boundary, never mid-task. Nothing to tell the user and nothing to write beyond `settings.json`; never edit the user's own settings for this, and never have a run type `/compact`: a built-in command reaches the model as plain text.
