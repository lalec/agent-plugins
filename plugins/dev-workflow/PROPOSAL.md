# Proposal: finish what was asked, on any machine

**Status:** proposal, 2026-12-30. Nothing here is built. No template, hook or contract line changes until its step below is picked up. Delete each section when its change ships; the contract then holds the rule.

**Goal.** You give one goal. The run carries it until every item is done or needs something only you can give, and the result is a pull request, not commits on one machine. Where it runs makes no difference to the rules.

**Why now**, measured on several installs and one account:

- On one day, 181 finished commits across three projects existed on one machine only. In one of those projects a push to `main` deploys production, so work was held back.
- 29 of 58 sessions that wrote a closing summary ended waiting for a person.
- A session asked to run every high item in two repos sorted 14 items, offered to run 5, listed the other 9 and stopped to ask.
- In one cloud session the push gate recorded results for five commits, and the dependency scan was skipped on all five. The same gate skips it on a person's machine.

## Before anything is built

Two branches, `ask-only-for-input` and `run-to-done`, are finished but not pushed, and they rewrite the same templates.

1. Push both, plus every project branch that exists on one machine only. Branches, not `main`.
2. Merge `main` (cloud sessions) into `run-to-done`, which already contains `ask-only-for-input`.
3. Re-read this file against the result. Drop whatever those branches already do. Changes 1 and 2 are the likeliest to shrink: `run-to-done` is recorded as keeping a task in repair while it converges, freeing disk instead of stopping, and never ending on a command for work the run could still do. This proposal was written without sight of either branch.

## The changes

| # | Change | Depends on | Try first |
|---|---|---|---|
| 1 | A goal runs to its end | 8, the two branches | one project |
| 2 | Ask only what the prompt left open | the two branches | same project |
| 3 | Pull request from the first task, deploy separate | nothing | a project where merging deploys nothing |
| 4 | Nothing ships with a known critical vulnerability | nothing | **first of all** |
| 5 | One file per log entry, roadmap item and check | all project branches merged | one project |
| 6 | Hooks that also run in Claude Projects | a test, below | a scratch repo |
| 7 | One workflow on any machine | the two branches | one project |
| 8 | A usage limit is a pause | 3, 7 | same project |
| 9 | Several runs at once | 8; better after 5 | same project |
| 10 | Slim the templates | 1–9 settled | five real tasks |

### 1. A goal runs to its end

**Today.** `/pilot <goal>` picks the items it can run. An item that needs a decision or a plan becomes a report row, and the person has to start the next command.

**Rule.** Before the loop, every item the goal covers gets exactly one route. None is only listed.

| Route | When | What the run does |
|---|---|---|
| run | the item is ready | works it as today |
| decide | one choice is missing | asks it in the opening gate with a recommendation, then runs the item |
| plan | too big, or several items lead to one risky change | plans it with `/blueprint`, then runs the children |
| close | it looks finished | re-measures it, closes it on evidence, otherwise returns it to another route |
| person | needs money, production, credentials, DNS or a machine this one is not | goes in one numbered list of steps for the person |

- **One sitting.** All `decide` questions, and the owned decisions of every `plan` item, are asked together before the first task. Nothing is asked after that, except the irreversible gate that already exists.
- **No answer.** A reversible choice takes the recommendation, marked `auto-selected on timeout`. An owned decision of a plan stays parked, as `/blueprint` requires today, and the rest of the goal continues.
- **A switched-off capability is a decision.** If a person turned something off, a run never turns it back on as a side effect of finishing an item.
- **Closing needs evidence from everywhere the work could be.** One session judged a plan finished because its children were closed on `main`, while another machine held further children nobody had pushed. Change 3 removes the cause. Until then a cloud run reports a plan as `looks finished` and does not close it.
- **The end.** The run stops at `runnable rows left: 0`, at a budget or allowance stop, or at a safety stop. The default `max_tasks` sizes a batch and no longer ends a typed goal: the run starts the next batch itself. A `--max-tasks` the person typed still ends it.

**Reuse, not a new mechanism.** `/blueprint` already asks its decisions once and has a "Write and run" answer. The run's follow-up rule already works children of a plan it is running. The missing part is the routing step in `pilot/references/plan.md` and the joint question. Claude Code's own `/goal` stays the outer loop for anyone who wants one; a goal should no longer need it. Findings that do not serve the goal are still filed and parked, not worked, because runs that worked everything they found never reached the next goal.

**Across repos.** This stays outside dev-workflow. A session never edits another repo, so one goal over two repos is one session per repo, or a Claude Project that starts one thread per repo (change 6). A `/pilot` whose goal names another repo works its own part and ends with the exact command for the other one.

**Done when** a goal covering ready, undecided, oversized and finished items ends with zero runnable rows and at most one question sitting.

### 2. Ask only what the prompt left open

**Today.** `/code` and `/fix` always ask Confirm unless a plan was just approved. A prompt that already said what to do, and not to merge or deploy, was still asked to confirm.

**Rule.** Confirm is asked only when the end state cannot be derived from the prompt, or two readings lead to different work. Otherwise the run prints `Done means` and `Verifying` and starts. `/pilot --items` already works this way.

- The set is still shown, so a person can correct it. Silence counts as acceptance only because it was shown.
- Choices the run made are listed at the end, each with what would undo it.
- A small copy or visual edit typed into `/code` takes the `/tweak` lane, and the run says so. Removing two footer links through the full pipeline cost about $2 at API prices.

**Done when** a prompt that states its end state and its limits runs with no question.

### 3. Pull request from the first task, deploy separate

**Today.** A cloud session pushes per task and opens the pull request at close-out. A run on a person's machine commits to the current branch, and holds everything when a push deploys.

**Rule.** Every run, on any machine, works on its own branch, opens the pull request after its first finished task, and updates it after each one. Merging and deploying are separate steps that a person asks for.

- The rule moves from `<PREFIX>-deploy § Cloud session` to `§ Push policy`, so it exists once. The cloud section keeps only what is special to that machine.
- A project with no remote works as it does today, and a project where pushing any branch deploys still asks first.
- `--no-push` stays, and the report says the work exists on one machine only.
- `/whats-up` puts work that exists on one machine at the top of Open.
- **One pull request per run, not per task.** Tasks in a run build on each other, so separate pull requests would have to be stacked and merged in order. An item that shares no files with the rest can still have its own run.

**Done when** ending a session at any task boundary loses nothing.

### 4. Nothing ships with a known critical vulnerability

**Today.** Three cases were reproduced against `scan.py gate` with a stub scanner that reports one critical advisory. All three pass, exit 0. The verdict code never looks at which machine it is on, and the first case was also run with `CLAUDE_CODE_REMOTE=true`: same result.

| Case | What the gate did |
|---|---|
| Critical published, the push touches no dependency file | never started the scanner |
| Critical in a package that was already there | scanned, found it, let it through |
| Commit scanned clean, critical published afterwards | reused the old result |

The first two are deliberate: an advisory with nothing to do with a change should not block that change. That is right for a work branch and wrong for a deploy. On top of that, a merge on GitHub runs no hook at all, and in several projects the merge is the deploy.

**Rule.** One command, `scan.py ship-check`, gives one verdict from three places. It looks up every package that would ship, live, whatever the diff touched. Package lists may be cached; answers may not.

| Where | On a critical |
|---|---|
| The push hook, on a work branch | reports it and lets the push through, so a fix can land and work is not lost |
| A check on every pull request | fails |
| The deploy itself, after the build and before anything goes live | **stops. This one decides**, because a green pull request goes stale |

- **Two things clear a critical:** a `not_affected` statement with its reason, or an exception a person approved with a reason and an end date. A filed roadmap item does not. An agent clearing one is a signal a person must accept, as today.
- **An advisory with no rating** is looked up through its aliases. Still unrated: it needs a decision.
- **No answer is a no at the deploy.** Scanner missing, timeout or database unreachable: held.
- **Every deploy route,** derived from `deploy-config.yaml`: CI, a manual workflow start, a script, the deploy skill. In CI the rules and exceptions are read from the default branch, not from the pull request.
- **The same workflow runs the project's lint, type and unit test commands.** Read-only permissions, actions pinned to a commit, no secrets, never `pull_request_target`. A project with a reusable test workflow gets a trigger, not a second workflow. Tests that need a network, an emulator or a paid service are left out by name.
- **Turning it on.** Upgrade lists today's criticals before the hold is active. A person then makes the check required in GitHub's settings; a run cannot.
- **What it does not cover:** a critical published after a deploy is already live. It shows at the next session or push.

**Done when** these cases give the same verdict with `CLAUDE_CODE_REMOTE` set and unset: the three above are held at the deploy; `not_affected` passes; an expired exception, a filed item and an unreachable database are held; a push that fixes one of two criticals on a work branch goes through; and a check that was green before the critical was published does not let the deploy run.

### 5. One file per log entry, roadmap item and check

**Today.** Every task adds to the top of `docs/project-log.md`, and edits `docs/roadmap.md` and `custom-tests.yaml`. Two branches that each finish a task conflict. A trial merge of a real project branch conflicted in the log and in `custom-tests.yaml`.

**Rule.** Each record is its own file: `docs/log/<date>-<time>-<hash>.md`, `docs/roadmap/<id>.md`, and one file per task's checks. Readers go through `graph.py`, which already parses all three.

- **Not `merge=union`.** Tested with two entries in the real format: Git reports a clean merge and drops the lines the entries have in common, so one entry loses its evidence.
- `graph.py` reads the old file and the new folder together, so history is not rewritten and a project can move at any time.
- The fallbacks that `grep` the log by name have to change in the same step. Thirteen plugin files name `project-log`.
- **Last to roll out in a project.** Any branch still adding to the old file conflicts with the move.

**Done when** two branches that each finish a task merge without a conflict, and both entries are intact.

### 6. Hooks that also run in Claude Projects

A [Project](https://code.claude.com/docs/en/claude-projects) lets one conversation run many cloud threads, which suits a goal across repos. Its cloud threads load a repo's skills, agents, commands and `CLAUDE.md`, but not the hooks in `.claude/settings.json`. Without hooks there is no push gate, no skill guard and nothing that keeps `/pilot` going.

Plugins enabled on the claude.ai account do load in those threads. The documentation does not say whether a plugin's hooks run there.

**Test first.** A plugin with one `SessionStart` hook that writes a file. Enable it on the account, start a Project thread, look for the file. Repeat with a `PreToolUse` hook that refuses one harmless command.

- **They run** → ship the hooks in the plugin. Each reads `governed-paths.conf` from the project and exits when there is none. An install must not register the same hook twice.
- **They do not run** → Projects are for research, planning and small fixes. Change 4 is the gate there, and `/pilot` stays in sessions with one repo.

Either way, a run should notice that its hooks are off and say so before it starts. That needs a marker only a real hook start can leave, because `cloud-start.sh` can also be run by hand and leaves the same stamp.

### 7. One workflow on any machine

**Today.** 28 lines across the four template files say what is different in a cloud session. Each is a second version of a rule, and each can drift.

**Rule.** No rule names a machine. A rule names what it needs, and one script says whether this machine has it.

`runtime.sh` prints one line per ability: `yes`, `no` or `unknown`, with the reason. It is the only file that may read `CLAUDE_CODE_REMOTE` or `uname`.

| Ability | Without it |
|---|---|
| hooks are active | say so first; `/pilot` does not start; change 4 still guards the deploy |
| can deploy | end in the pull request |
| has secrets | the check that needs one is `blocked` |
| can run containers | start Docker once, then `blocked`. Starting `dockerd` worked in a cloud container; images for another processor type were not tested |
| can read usage | see change 8 |
| can wake itself | see change 8 |

- **Most differences disappear** instead of moving. With change 3 every run ends in a pull request, so the cloud rule becomes the only rule.
- **What stays different is setup,** not behaviour: a fresh clone needs its packages installed.
- **Kept honest by a test:** no template outside `runtime.sh` may match `CLAUDE_CODE_REMOTE` or `cloud session`, and every hook case runs in both modes and must give the same verdict.

**Done when** that test passes and one goal, run once on each kind of machine, asks the same questions and ends in the same kind of pull request.

### 8. A usage limit is a pause

**Today.** The run predicts whether the next task fits in what is left, and ends if it might not. What it needs to restart is in `.claude/pilot/` and `.claude/handovers/`, which are ignored by Git, so only that machine can continue. In a cloud session usage is treated as unknown, so a scheduled run exits at once.

**Rule.** Any stop is handled the same way: a limit, a crash, a reclaimed cloud machine, a closed lid. The run's state is in Git, so whoever comes next continues.

1. **Save at every stage, not only every task.** After dev, after qa and at close-out: commit, push, and write the next step to the run's file. That file lives on a branch named `dev-workflow/runs`, one small file per run: goal, items, owner, branch, pull request, next step, last update. It holds no code and is never merged. A stop then costs one stage at most.
2. **Starting is resuming.** `/pilot` first looks for an unfinished run it may continue. There is no separate resume command, and it does not ask.
3. **No prediction.** Start the next task while the 5-hour window is under 90% used. Above that, save and wait for the reset. 90% is a starting value, not a measured one. A task cut off in the middle is resumed from its last stage. The weekly `--budget` stays, because it is a person's choice about money, not a guess about time.
4. **Waking up is the only part that depends on the machine.** Use the first that works: Claude Code's own continue after a limit, then one wake-up set for the reset time, then the next session that opens in the repo. All three run the same step 2, so a missed wake-up costs time and not work.

**Usage can be read in the cloud.** The session's own event list carries `rate_limit_event` with both windows, their share used and their reset times. Read on 2026-12-30: 7% of five hours, 6% of the week. `usage-snapshot.sh` gets a second source and keeps the arithmetic.

**To test first.** Claude Code documents continuing by itself for an open terminal session and for Project threads. For a single cloud session it does not say. A wake-up set in advance does not depend on the answer.

**Done when** a run killed at a random point is finished by a different machine, with no repeated task and no question.

### 9. Several runs at once

**Today.** One run per repo, held by a marker file on one machine. Two cloud sessions cannot see each other's marker, so both would take the same item.

**Rule.** The run files from change 8 are also the list of who works on what.

- **Claiming an item is a push to that branch.** Git accepts one of two competing pushes. The other run fetches, sees the item is taken and picks another.
- **Taking over is the same push.** A run may be continued by another when it is waiting for a reset or its last update is over 6 hours old. The old owner's next save is refused, so it stops instead of overwriting.
- **Items that touch the same files go to one run.** The run file lists the paths, and `/pilot` skips an item whose paths another run holds.
- **All runs share one allowance.** Each reads the same figures, so all pause and resume together. Start with two per repo and raise it on evidence.
- `/whats-up` reads this branch, so it answers "what is running" from any machine.

**Tested as a prototype:** six clones claimed from four items at the same moment. Four got one each, two got none, no item was claimed twice. After a takeover the old owner's push was refused. Not tested: pushing this branch from a cloud session, which may ask for permission.

**Better after change 5.** Until then, parallel runs conflict in the log and the roadmap when they merge.

**Done when** two sessions started with the same goal finish it together, with no item done twice.

### 10. Slim the templates

The command templates are about 40,500 words, the lifecycle templates 25,300 and the hook templates 11,900. 28 of 67 recent plugin commits were about push rules or gates.

- **Try before cutting.** Write a short `/code` that states the outcome, the checks and the limits, and leaves the method to the model. Run it and the current one on the same five real tasks. Compare cost, questions asked, rework, and what review found.
- **Keep** what a hook or script enforces and what a measured failure paid for. **Cut** text that tells the model how to do what it now does unprompted.
- **Changes 7 and 8 remove text:** the cloud variants and the per-task forecast rules go.
- **From now on** a change to a template removes at least as many words as it adds.

**Done when** the short version is no worse on rework and findings. Otherwise the text stays, and this section records why.

## Order

1. **Change 4, now.** It is mostly `scan.py` and one new workflow, which the two unpushed branches do not touch by their notes. The hook and skill text it needs is kept small for that reason.
2. The test in change 6, and the wake-up test in change 8. Neither changes a template.
3. The preparation above, when the two branches are available.
4. Changes 7, 3 and 8 together in one project: they rewrite the same rules, and 8 needs the pushes that 3 introduces.
5. Changes 2 and 1.
6. Change 5, project by project, when no old branch is left. Then change 9.
7. Change 10.

Each change ships with its contract line, README text and upgrade step, as the contract requires.

## Decisions for the owner

Each has a recommendation, which stands unless changed.

| Decision | Recommendation |
|---|---|
| Pull requests in every project, or only where a push deploys? | Every project. One path is simpler, and it is what makes parallel work safe. |
| May a run merge low-risk pull requests itself? | Not yet. Decide after change 4 has run on real pull requests. Auth, migrations and production always stay with a person. |
| May a run take its own recommendation on a reversible choice nobody answered? | Yes, listed at the end with what would undo it. |
| May an unattended run start when usage cannot be read? | Yes, when it carries `--max-tasks`. |
| May a run continue by itself after a reset? | Yes. It continues work already approved, and change 4 guards what ships. |
| Does a critical stop a deploy that has nothing to do with it? | Yes, unless a person approved an exception with an end date. |
| Does a typed goal continue past the default `max_tasks`? | Yes. Budget, allowance and safety stops still end it. |

## Not proposed

- **Secrets in cloud sessions.** A check that needs one stays blocked.
- **A run that edits two repos.**
- **Automatic production deploys.**
- **A scheduled audit as the safeguard.** It leaves a gap between runs; change 4 checks at the moment of shipping.
