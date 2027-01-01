# dev-workflow

A multi-agent delivery workflow for Claude Code. One agent builds, one reviews and tests, one ships and logs — each gating the next, so nothing reaches prod unreviewed or undocumented. You say what done looks like; it works out what would prove that and holds the work to it, one task at a time or a whole batch unattended.

> Agent and skill names are prefixed with a name you choose during setup. Examples below use `myapp`.
>
> Workflow terms (close-out, lane, slot, UAT…) are explained under [Terms](#terms).
>
> **Claude Code only.**

---

## What it installs

| Component | What it does |
|---|---|
| `myapp-dev` | **The builder.** Loads the right domain skills, writes the code, runs the quality checks, deploys non-prod and hands off a report, so QA always tests a live stack. |
| `myapp-qa` | **The gatekeeper.** Reviews the code with Claude Code's `/code-review`, runs the security scanners, runs the tests, then walks the end state itself as your declared test user — never as you, never on prod. A fix goes back to `myapp-dev`; a check it can't run is reported *blocked*, never skipped. |
| `myapp-pm` | **The closer.** Confirms QA ran, ships prod when asked, writes the delivery log, refreshes docs and advances the roadmap, so the audit trail writes itself. |
| `myapp-verify` | **The runner.** Walks one slice of a test set too big for one context, on the cheaper model with a hard turn cap, so a fan-out costs what it says. |
| 8 lifecycle skills | `log`, `review`, `debug`, `deploy`, `test`, `skill`, `docs`, `graph` — one per delivery concern, shared by every agent. |
| Delivery graph | `myapp-graph` indexes the delivery log, checks, path ownership and git, so agents ask "what verifies this file" instead of re-reading files. Rebuilt in under a second, gitignored. |
| Domain skills | One per source directory, generated from your structure. Each owns its paths and its lint/type/test checks, and updates itself as the code changes. |
| 18 hooks | Keep the process from being skipped: skills load before edits, handoffs are gated, nothing pushes without a close-out and a security check, and a `/pilot` run can't stall or overspend. See [the hooks](#how-the-hooks-enforce-correctness). |
| Secrets wrapper | **Values stay out of sight.** Secrets are used by name through `srun`, from your Keychain, 1Password, Dashlane, LastPass, AWS or GCP, and masked out of output. It is its own plugin; `/srun:setup` protects any other project too. |
| `/code`, `/fix` | Run the full pipeline (dev → qa → pm) from one line, with one gate that states what done means and what will prove it. `--prod` ships after sign-off, `--no-push` stays local, `--regression full` runs the whole suite. |
| `/pilot` | **The autonomous lane.** Give it a goal or roadmap ids; it sorts everything the goal covers first — ready, needs your decision, needs a plan, already finished, only you can do — asks what it needs in one sitting, then works task after task unattended until nothing is left, within your Claude allowance and a weekly budget, and ends with one close-out. `--gates` puts your open decisions to you in one sitting. |
| `/tweak` | The light lane for small rounds — pixel nudges, copy, hotfixes — verified inline, with one close-out at push time. |
| `/audit` | Turns scanner output into decisions: each finding is exploitable here or not, with the reason. See [Decide which vulnerabilities matter](#decide-which-vulnerabilities-matter). |
| `/revert` | `git revert` (never reset), scoped re-verification and a logged reversal. |
| `/tidy` | Sorts leftover work — dirty tree, stashes, worktrees, stale branches — into commit, deliver, discard or ignore, after checking history for what each one is. |
| `/design` | 2–3 HTML variants built on your app's existing patterns and words; the winner goes to `/code` *(if a design skill is present)*. |
| `/whats-up` | Where the project stands, read cold: what's blocked on you, what's half-finished, what to do next, with the commands to paste. Changes nothing. |
| `/next` | Starts the command `/whats-up` gives as *Next*, so you don't paste it. |
| `/roadmap` | Ranks open items, milestone first, and runs the top ones as a `/pilot` mission or one through `/code`. |
| `/blueprint` | Plans on the strongest model and writes the plan to the roadmap as items sized for `/pilot`, each checked against the code first. |
| `/handover`, `/proceed` | Save a session's state to a file and pick it up in a fresh session, with a drift check first. |
| `/wrap` | Close out work done outside `/code`/`/fix`: review, log, docs, reference sync, push (`--no-push` to skip). |
| Living docs | `docs/roadmap.md`, `docs/project-log.md`, `docs/workflow.md` — kept current by the agents. |

---

## Security

Security runs inside the workflow, while you build, not as a review at the end:
- **Your own code.** The scanners check each task's changes for flaws such as injection, cross-site scripting or a committed secret, and an exploitable one is sent back to the dev agent to fix in the same task, so it is fixed before it ships, while the change is still open and cheapest to fix.
- **Your dependencies.** A change to a dependency file is checked against published vulnerabilities, and the dependency watch re-checks the whole tree daily in the background, so a package flagged after you added it is not missed. **Nothing goes live with a known critical one**, even one published minutes ago in a package you didn't touch: a pull request check and each deploy job look it up again, on GitHub, so it doesn't matter which machine did the work. A critical advisory is named before your next task, and `/audit` turns an advisory with a fixed version into an upgrade `/pilot` can run.
- **More findings than anyone can read.** A scanner reports every match, whether or not an attacker can reach it in your app. The QA agent triages each new finding — exploitable here, or not, with the reason — so you spend time only on what can be reached.

**How it stays out of your way**
- **Early.** The scanners run inside the QA agent's review of each task, before anything is pushed.
- **Cheap and fast.** The scanners run locally and in parallel, take seconds, and spend no model tokens. The dependency watch runs in the background.
- **Gated.** A push or prod deploy waits until every scanner has read what ships and every new finding has a decision. A PR is opened from a pushed branch, so it has passed the gate first.
- **Prioritised.** Only findings a change introduces can block its push; older findings wait in a backlog that `/audit` ranks by risk — what an attacker can reach, and how directly.

**How a change gets through**

```mermaid
flowchart TD
    A(["1 · A task changes code"]) --> B["2 · Scanners run<br/>during QA review"]
    B --> C["3 · The QA agent triages<br/>each new finding"]
    C -- "exploitable" --> F["Fixed by the dev agent<br/>in the same task"]
    F -. "scanned again" .-> B
    C -- "none, or not exploitable" --> D{"4 · Push:<br/>security gate"}
    D -- "something unresolved" --> H["Push blocked:<br/>the gate names what is missing"]
    H -. "resolved, push again" .-> D
    D -- "needs your approval" --> Q["Asks you"]
    Q -- "approved" --> S(["5 · PR / Deploy"])
    D -- "clean" --> S
```

A blocked push lists each reason: a finding with no decision, an exploitable one still open, a scanner that failed, or a fix not yet verified. Resolve them and push again. After the push, a PR or a deploy is your call.

**What it looks for.** A scanner runs only when a change touches the files it reads. Each one is a default you can replace: any tool that writes SARIF can take its place in `scanners.yaml`. A tool that uploads your code to a vendor is used only if you add it yourself. Swapping a scanner changes the security setup, so the push carrying that change needs your approval.

| Looks for | Default tool | When |
|---|---|---|
| Secrets committed to git | gitleaks | Each task and push |
| Weaknesses in your code, such as injection or cross-site scripting | Semgrep | Each task and push |
| Known flaws in your dependencies | osv-scanner, then the dependency watch | Each task and push; the whole tree daily, sending only package names and versions |
| Misconfigured infrastructure — Terraform, CloudFormation, Kubernetes, Helm, Dockerfiles | Trivy | Each task and push |
| A misconfigured live site | ZAP passive scan | After a prod deploy. Findings are filed; the deploy is not rolled back |

**What no scanner checks.** The QA agent also checks that:
- a package the task added exists and isn't a look-alike name;
- in an app that calls an LLM, the code validates any URL, command or file path the model picks before using it.

Secret values are kept out of the transcript: the agent uses them by name through `srun`, which blocks reading them and masks anything shaped like a credential.

**What you need to know**
- A scanner that fails counts as not run, never as clean. If its retry also fails, the push is blocked.
- **The agent can't approve its own work.** A push that changes or silences the security checks, or dismisses a finding it just introduced, needs your approval.
- A fix to a code flaw is accepted only once a test that repeats the attack passes against it.
- No agentic security review runs inside the workflow. To add one, run the `claude-security` plugin's GitHub Action on pull requests or on a schedule.

---

## Prerequisites

**Required**
- Claude Code (`claude`), installed and signed in.
- A git repo, `jq`, and `python3` — the delivery graph needs it; standard library only.
- The [`srun`](../srun/README.md) plugin — installed with this one.

**Recommended**
- Security scanners — gitleaks, Semgrep, osv-scanner, Trivy, and ZAP for a live site *(optional, needs Docker)*. Install puts any missing ones on the machine for you. Any SARIF tool can fill a slot; one that sends code to a vendor is used only when you name it.
- [`agent-browser`](https://github.com/vercel-labs/agent-browser) — browser automation for E2E checks. Install warns if it's missing.
- [`skill-creator`](https://github.com/anthropics/skills/tree/main/skills/skill-creator) — used to write and update skills. Install warns if it's missing.
- [`ui-ux-pro-max`](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) and [`visual-assets`](https://github.com/lalec/agent-skills/tree/main/visual-assets) — design and icons *(only with a design skill; any equivalent works — update the reference in `myapp-design/SKILL.md`)*.
**Optional**
- `autoContinueAtUsageLimit` for attended sessions, and `PILOT_NOTIFY_URL` (a Discord or Slack webhook) to receive run reports.

QA's code review runs at the `/code-review` effort you last set; `/code-review high` sets it for later runs.

---

## Install (fresh project)

```
/plugin marketplace add lalec/agent-plugins
/plugin install dev-workflow@agent-plugins
/dev-workflow:install
```

Run the last line from your project root. It stops if the project already has an install — use `/dev-workflow:upgrade` then. You answer three questions: your prefix, the domain skill → path mapping, and which packages your product can't run without (they get pinned). It ends with the open-advisories line and `Next: /audit`.

When a check needs a login or a key, the agent names the secret and where it goes — `srun add NAME` in your own terminal, or your password manager — so you never type a value into the chat. Install also offers to save your status line's usage figures so `/pilot` can see your allowance; it doesn't edit your own script, and one settings line undoes it.

---

## Upgrade (existing install)

```
/dev-workflow:upgrade
```

Shows every fix the latest templates would apply, waits for your yes, then applies only those. It names any script of yours that reads something it would remove. `--yes` applies everything and lists what needs your judgement afterwards. The push that carries an upgrade asks you once, since it changes the security checks' own files.

With several projects open in their own sessions, run `/dev-workflow:rollout` once instead. It upgrades each idle session in its iTerm tab and leaves a running `/pilot` alone. `--restart` also updates Claude Code and relaunches each session; `--dry-run` shows what it would do. macOS and iTerm2 only.

---

## Daily workflow

### Implement a feature
```
/code <describe the feature>
```
Runs `myapp-dev` → `myapp-qa` → `myapp-pm`. It opens with the repo's state — uncommitted work, unpushed commits, unproven checks, and one line of open advisories. Then one gate tells you what *done* means and what will prove it; type to correct it, or say nothing to agree. At the push, anything only you may accept is put to you as a question. A dev server it starts listens on `localhost` only and stops when the run ends.

### Fix a bug
```
/fix <describe the bug or regression>
```
Runs `myapp-debug` → `myapp-dev` → `myapp-qa` → `myapp-pm`.

### Run a whole batch autonomously
```
/pilot <goal — e.g. all open roadmap items, or improve an area until criteria pass>
```
It gives everything the goal covers a route, asks once up front (when you typed the item ids, only for a decision that's missing), then works unattended until nothing is left:
- A decision a task needs is taken the way the run would recommend, and reported, so one word overturns it.
- Anything that can't be undone, spends beyond its grant or reaches real people is parked for you.
- Push and prod deploy happen once, at the close-out. A push carrying something only you may accept waits for you under Open.
- It pauses between tasks before the 5-hour limit and sets one wake-up for the reset, rather than dying mid-task.
- A task QA sends back is repaired for as long as each round fixes what QA named. Only a problem that survives two rounds, the second a different approach on your session's model, fails the task. A failed task holds back the tasks that need it, and the rest still run.

`--max-tasks N` caps what you selected; `--unattended` skips the gate, so a loop over named items never waits on you. It ends with a mission report and, if it stopped short, a resume line.

Any command that declares how work reaches it becomes a lane `/pilot` can route to. A lane that spends credits runs against a budget you grant at the gate. A plan across repos runs each repo's half in its own session (`/pilot --items other-repo:umbrella-id`), and the sessions message each other when one side finishes what the other waits on.

```
/pilot --gates
```
Re-measures each open decision first: ones the evidence has killed close themselves, ones waiting on a trigger stay put, and the rest come back as one table with a recommendation per row, answered in one reply.

### Let it run while you're away
```
/loop 30m /pilot --max-tasks 1
```
`/pilot` with nothing after it is the **standing mission**: what `/whats-up` would say needs doing — a critical advisory first, then started work, then the backlog — asking nothing. It stops on:
- the **weekly budget** (`--budget`, default 30 points of your 7-day allowance, counted across every run);
- a stop file — `touch .claude/pilot/stop` ends it at the next task;
- three failed tasks in a row, or a nearly full disk;
- the **daily cap** on paid services your tests call (`PAID_DAILY_CAP` in `governed-paths.conf`, worked out at install).

Paths in `UNATTENDED_DENY` (deploy and auth by default) are never touched unattended, except version changes from an `/audit` upgrade item. Everything is held at UAT until you've seen it. Use a fixed interval: a self-paced loop has nothing to wake it after the usage limit refuses a turn.

To run toward a goal instead of a timer, use Claude Code's `/goal`:
```
/goal <your condition, e.g. all high-priority roadmap items done or parked> — each turn run /pilot --max-tasks 1 --unattended; stop when the report says runnable rows left: 0 or budget spent
```
Every report ends with `runnable rows left:` and `budget:` lines for it to read.

- A run holds the Mac awake while the session is open.
- To check in, run `/whats-up`, then `/pilot --gates`.
- For a schedule that survives a closed terminal, use the Desktop app: **Routines → New routine → Local**, this folder, `/pilot --max-tasks 1`, hourly. A bare `/loop 30m` reads `.claude/loop.md`.
- Agents run on Sonnet by default; an item `/blueprint` marked *hard*, or `--agents session`, runs on your session's model.

### Run it in a cloud session

Any command works in a [cloud session](https://code.claude.com/docs/en/claude-code-on-the-web) on claude.ai/code, so a run doesn't need your machine. It always ends in a pull request: it deploys nothing, and merges only when you ask. When a push to your default branch deploys, merging deploys, and the pull request says so.

**Set up once:** create a cloud environment at claude.ai/code with [`shared/cloud-setup.sh`](shared/cloud-setup.sh) as its setup script. It installs the security scanners the push needs; the network settings are at the top of the file. One environment serves every project.

**Then, per run:** pick that environment, one repo and Auto mode, and type `/code …` or `/pilot …`. The project's packages install themselves at the start. Tasks are pushed as they finish, because an idle machine is reclaimed.

**Limits:**
- One repo per session. With several, or in a Claude Project, the repo's hooks don't load, so none of the checks run.
- `/pilot` can't see your usage figures there, so its weekly budget doesn't apply: a run ends when its tasks and their follow-ups are done, or at your Claude limit. `--max-tasks` makes it smaller. A scheduled or looped run doesn't start.
- No secrets reach the machine, so a check that needs one is reported as blocked.
- Your own `~/.claude/CLAUDE.md` doesn't load. The project's `CLAUDE.md` carries your commit style instead.

### Iterate on something small
```
/tweak <describe the visual/copy/hotfix round>
```
Inline-verified, no subagents. The close-out runs once at the end; the `close-out-gate` hook blocks `git push` until it has.

### Decide which vulnerabilities matter
```
/audit
```
`/audit` tells you which findings an attacker can reach.
- Each finding gets one status, and `not exploitable` must name why: not shipped, not in the build, never called, not reachable by attacker input, or behind a control that can't be turned off.
- It takes each package whole, a few at a time, and saves each batch, so a run cut short keeps what it decided; `--max-packages 5` bounds it.
- Anything not reached is counted as undecided, never as clean.
- A container backend is scanned as its image, so the base image's packages count.
- Answers are kept until the package version moves.

An advisory with a published fix becomes an upgrade item `/pilot` can run; once a check stops finding it, it stops counting. Zero means nothing unjudged or unfiled; a flaw with no upstream fix is shown as its own count. A check that failed, or is over three days old, says so rather than reading as zero.

### Roll something back
```
/revert <commit or description of what to undo>
```
`git revert` (never reset), re-runs the affected checks, logs the reversal.

### Clean up a dirty working tree
```
/tidy
```
Checks history before judging each leftover — a file whose replacement already landed is *superseded*, not accidentally deleted. Proposes commit / deliver / discard / ignore / keep per item and applies it safely (`discard` becomes a named stash, `git branch -d` never `-D`). `/code`, `/fix` and `/pilot` send you here when leftovers overlap their paths.

### Design a UI feature *(if design skill installed)*
```
/design <describe the UI to design>
```
2–3 HTML variants, opened in the browser; your pick goes to `/code`. `myapp-design` first looks at how your app already does the same thing and matches it, or records why not. Icons come from your icon set or the asset skill, never drawn by hand. Copy uses your users' words, and a project list of internal terms keeps them off screens. Em dashes in new copy are flagged.

### Pick up where you left off
```
/whats-up
/whats-up <feature or path>
```
Reads every store that outlives a session — roadmap, unproven checks, unpushed commits, waiting decisions, the working tree — and changes nothing.
- It says whether you're *blocked on a decision*, *carrying more than you're finishing*, or *clear*.
- Half-finished work gets its own row with how long it's been idle.
- A decision is put to you only if you can make it today.
- It ends with three commands to paste: *Next*, *All* (one `/pilot` mission), *Loop all*.
- A word after it filters to one feature or path.

To skip the paste:
```
/next
```
It starts the *Next* command from the report you just read, or reads the project itself when there is none. It asks nothing of its own; the command it starts still asks what it normally would. It stops and tells you when the next step is yours to do, or when something is already running.

### Continue in a fresh session
```
/handover
/proceed
```
`/handover` saves what a fresh session needs to carry on — the goal, commits made, the working tree, what's verified and still open, and how to resume — to `.claude/handovers/`. In the new session, `/proceed` reads it and first checks what changed since; if a lot did, it asks before resuming. Use it mid-session; `/whats-up` is for starting cold.

### Work the roadmap
```
/roadmap
/roadmap high priority --max-tasks 4
```
Ranks open items — milestone first, then started work, priority and dependency order — and hands the top set to `/pilot` or one item to `/code`/`/fix`.

### Plan something bigger than one task
```
/blueprint <goal that spans several tasks>
/blueprint <roadmap id that is only a name>
```
Plans on the strongest model, so the cheaper agents building it don't have to guess.
- It writes one umbrella item with the decisions made, plus child items each sized for one run — lane, dependencies, model, where it lands, what *done* means, and checks with expected values.
- Each value is tried against the code before it's written down.
- Decisions that are yours come to you once.
- Its only write is the roadmap. *Write and run* starts `/pilot --items <umbrella> --no-push` at once, or run `/code <first item>` to sit in on the first one.
- If the gate times out, `/blueprint <its id>` resumes it.

A migration also gets: how old and new coexist, the cutover order, a last item that walks a real user journey across the change, and a cleanup item with a trigger. A plan across repos keeps its umbrella in one repo and its steps in each repo's roadmap, linked as `other-repo:item-id`. It's `/blueprint` because Claude Code's `/plan` is plan mode. It runs on Fable; change its frontmatter if your account doesn't have it.

### Wrap up ad-hoc work
```
/wrap <description of what changed>
```
Close-out for changes made outside `/code`/`/fix`: runs `myapp-log`, `myapp-docs` and `myapp-skill` reference sync.

---

## What gets verified

You describe the outcome; the workflow derives the checks from one sentence of *done* and re-runs them against the live stack whenever they're relevant.

| Question | Answer |
|---|---|
| **Who writes them** | The agents, from the stated outcome. You correct them at the gate. |
| **How they run** | Endpoint and datastore checks run in batches with short timeouts. A browser check is recorded on its first walk and replayed after; the agent still judges the screenshot. |
| **What always runs** | Smoke, this task's checks, and earlier checks on the same files. A passing check on untouched code is carried forward, and reported as carried, not fresh. |
| **How wide it goes** | Decided from what changed. Only you can ask for the whole suite (`--regression full`), and you see the price first. What the budget doesn't reach is recorded as unproven. |
| **What the build can change** | Nothing you'd notice only in prod. Packages your product can't run without are pinned; every build starts the app before it takes traffic. |
| **What costs money** | Paid-service tests run as a sample while building and in full only on the sign-off pass. At the daily cap, paid tests stop and the task waits for the next day. Install checks your cloud budget alerts reach a confirmed address. |
| **What it leaves alone** | Anything it didn't make. It deletes only records it created and stops only servers it started, by process id. |
| **When it can't run** | Recorded *blocked* with the reason — never a pass. |
| **Where it goes then** | Back for another fix if local could run it; walked after deploy if only prod can; deferred with its trigger if it waits on a job or webhook. |
| **What reopens** | Anything unproven resurfaces at the next `/code`, `/fix` or `/pilot`. A check that can never run again is *retired* with the reason. |

---

## What you get back

Every command that closes work ends with the same five blocks:

| Block | What it tells you |
|---|---|
| **Verdict** | One line: the state of the work, and whether it needs you. |
| **Learned** | Up to three bullets that change your picture, often none. |
| **Status** | One row per thing meant to happen, with one word: `needs you`, `failed`, `not done`, `not proven`, `done`, `proven`, `n/a`. |
| **Open** | Your inbox: what needs you now, each with the exact thing to run and the run's recommendation. Nothing open says `None`. |
| **Emerged** | Everything else the run found, ranked, each with where it now lives. |

Then one last line: the command to run next — usually one `/pilot` over every open item — or `none — nothing open, safe to start a fresh session`. Code written is `done`; a journey actually walked is `proven`.

---

## How the hooks enforce correctness

| Hook | Fires on | What it does |
|---|---|---|
| `skill-guard.sh` | Edit / Write | Blocks editing an owned path without its skill loaded |
| `path-coverage-check.sh` | Write | Blocks a new file in a governed root with no owner |
| `dependency-guard.sh` | Bash | Blocks `pnpm add`, `npm install`, `yarn add` or `pip install` without `myapp-skill` loaded |
| `package-edit-guard.sh` | Edit | Blocks adding packages to `package.json` directly without `myapp-skill` |
| `pre-handoff-check.sh` | Skill + Task/Agent | Blocks handing to `myapp-qa` with uncommitted changes or lint/type errors in the changed part, and any dispatch after a stop file or at the paid cap |
| `paid-meter.sh` | Bash | Blocks a paid test once today's cap is reached or usage can't be read |
| `close-out-gate.sh` | Bash | Blocks `git push` before the close-out has logged governed or deploy changes (`CLOSEOUT_OVERRIDE=1` overrides) |
| `security-gate.sh` | Bash + Skill | Blocks `git push` or a prod deploy until every scanner has read what ships, every new finding has a decision and every flaw fixed in code has a passing replay test; asks you about anything only you may accept. A crash or timeout blocks. Catches `git -C <dir> push` and `srun … git push` too (`CLOSEOUT_OVERRIDE=1` skips the checks for a push only, and only with your yes). Looks up known critical vulnerabilities at that moment: lists them on a work branch, blocks a push to the default branch or a prod deploy. In a cloud session it also asks before a merge, a workflow start or a push to the default branch |
| `ref-sync-check.sh` | Bash (post) | Warns after a commit that drifts from reference docs, `REF_WATCH` or `deploy-config.yaml`, or adds an em dash to user-facing copy |
| `skill-mark.sh` | Skill (post) | Records loaded skills for the guards and the delivery log |
| `post-commit.sh` | Bash (post) | Reminds to run `myapp-log` after a commit |
| `agent-mark.sh` | Subagent stop | Sends a pipeline agent back once to write its missing handoff |
| `pilot-cleanup.sh` | Session end | Clears only this session's `/pilot` marker |
| `precompact-handover.sh` | Before compaction | Holds compaction inside a `/pilot` task until its handover is written; otherwise writes a fallback handover |
| `pilot-continue.sh` | Turn end, after a compaction | Sends a stalled `/pilot` run on to its next step once, and points it back at its handover after a compaction |
| `limit-mark.sh` | API limit error | Records the moment the usage limit hit, so the next `/pilot` resumes the run |
| `cloud-start.sh` | Session start | In a cloud session only: fetches the full history, installs the project's packages and says what failed |
| `scan-due.sh` | Session start | Never blocks — names a critical advisory, and starts the day's advisory check |
| srun `guard.py` | Bash, Read, Grep | Blocks printing a `.env`, anything under `~/.aws` or `~/.ssh`, a password-manager entry or the environment; `grep -c` and `.env.example` stay allowed |
| srun `redact.py` | Any tool (post) | Never blocks — masks anything shaped like a credential (`sk-…`, `ghp_…`, AWS keys, JWTs) |

All path → skill ownership lives in `.claude/hooks/governed-paths.conf`; hooks pick up edits automatically.

---

## Verify the install

The hooks watch Claude's tool calls, not your own terminal, so ask Claude to do each step in a fresh session. Each one should be blocked:

1. **Skill gate.** Ask Claude to edit a file under an owned path (e.g. `src/`) before loading its domain skill.
   - Expected: `Skill gate: ... is owned by myapp-backend — invoke it first`
2. **Dependency gate.** Ask Claude to add any package with your package manager (`pnpm add`, `npm install`, `yarn add` or `pip install`).
   - Expected: `Dependency gate: ... invoke myapp-skill first`
3. **Pre-handoff gate.** Leave a change uncommitted, then ask Claude to invoke `myapp-qa`.
   - Expected: `Pre-handoff gate: uncommitted changes detected`

---

## Customising after install

| Change | How |
|---|---|
| Add a new domain (new source dir) | Invoke `myapp-skill` — it owns `governed-paths.conf` |
| Change path → skill ownership | Edit `.claude/hooks/governed-paths.conf` |
| Add a reference file to a skill | Invoke the domain skill — it manages its own `references/` |
| Update `docs/workflow.md` | Invoke `myapp-docs` |

---

## Terms

| Term | Meaning |
|---|---|
| **Close-out** | The end of a run: it writes the delivery log, refreshes the docs and the roadmap, pushes unless you held it, and reports back. |
| **Delivery log** | `docs/project-log.md` — one entry per delivered change, with what was verified and which skills ran. |
| **Governed root, owned path** | Both live in `.claude/hooks/governed-paths.conf`. A governed root is a top-level source directory every file of which must have an owner. An owned path is one mapped to a domain skill; editing it needs that skill loaded. |
| **Lane** | A route work can take: the full pipeline (`/code`, `/fix`), the light lane (`/tweak`), or any command that declares how work reaches it. |
| **Open** | The block in every report that lists what needs you now. See [What you get back](#what-you-get-back). |
| **Points** | The weekly budget's unit: percentage points of your 7-day Claude usage allowance. |
| **Slot** | One kind of security check — secrets, code, packages, infrastructure, image, live site — listed in `scanners.yaml` and filled by a tool. |
| **UAT** | User acceptance testing: you look at the result yourself before it counts as accepted. |
| **Umbrella item** | The parent roadmap item `/blueprint` writes. It holds the decisions; its child items are the tasks. |
