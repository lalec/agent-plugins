# Proposal: finish what was asked, in the cloud

**Status:** proposal, 2026-12-30. Nothing here is built. No template, hook or contract line changes until its step below is picked up. Delete each section when its change ships; the contract then holds the rule.

**Goal.** You give one goal. The run carries it until every item is done or needs something only you can give, and the result is a pull request, not commits on one machine.

**Why now**, measured on several installs and one account:

- On one day, 181 finished commits across three projects existed on one machine only. In one of those projects a push to `main` deploys production, so work was held back.
- 29 of 58 sessions that wrote a closing summary ended waiting for a person.
- A session asked to run every high item in two repos sorted 14 items, offered to run 5, listed the other 9 and stopped to ask.

## Before anything is built

Two branches, `ask-only-for-input` and `run-to-done`, are finished but not pushed, and they rewrite the same templates.

1. Push both, plus every project branch that exists on one machine only. Branches, not `main`.
2. Merge `main` (cloud sessions) into `run-to-done`, which already contains `ask-only-for-input`.
3. Re-read this file against the result. Drop whatever those branches already do. Changes 1 and 2 are the likeliest to shrink: `run-to-done` is recorded as keeping a task in repair while it converges, freeing disk instead of stopping, and never ending on a command for work the run could still do. This proposal was written without sight of either branch.

## The changes

| # | Change | Depends on | Try first |
|---|---|---|---|
| 1 | A goal runs to its end | the two branches | one project |
| 2 | Ask only what the prompt left open | the two branches | same project |
| 3 | Pull request from the first task, deploy separate | nothing | a project where merging deploys nothing |
| 4 | Checks on every pull request | nothing; needs no template change to try | every project |
| 5 | One file per log entry, roadmap item and check | all project branches merged | one project |
| 6 | Hooks that also run in Claude Projects | a test, below | a scratch repo |
| 7 | Close the cloud gaps in `/pilot` | nothing | one project |
| 8 | Slim the templates | 1–7 settled | five real tasks |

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

### 4. Checks on every pull request

**Today.** The security gate and the tests run inside the session. Three of three projects checked had no checks on their pull requests, so a merge rests on the report. In a session where hooks do not load, nothing enforces the gate.

**Rule.** Install and upgrade offer one workflow that runs on `pull_request`: lint, types, unit tests and the scanners, using the commands the project's skills already declare.

- `permissions: contents: read`, actions pinned to a commit, no secrets, no deploy. It never uses `pull_request_target`.
- A project that already has a reusable test workflow gets a trigger, not a second workflow.
- Tests that need the network, an emulator or a paid service are left out by name, never skipped silently.
- The workflow file is a control file: changing it needs a person's yes, as with the hooks.
- A person then makes the check required and protects the default branch in GitHub's settings. A run cannot do that.

**Done when** a pull request with a failing test cannot be merged.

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

### 7. Close the cloud gaps in `/pilot`

Running `/pilot` in a cloud session shipped with cloud support. Three gaps are left.

- **Scheduled runs.** A scheduled firing exits in the cloud because the usage figure is always unknown there, so a nightly run is impossible. Allow it when the schedule itself carries `--max-tasks`: the person has then set the bound that the usage figure would have set.
- **Docker.** A check was recorded as blocked because Docker was not running. Starting `dockerd` in a cloud container worked, and a test container ran. Images for another processor type were not tested. Start it before recording a container check as blocked.
- **Several repos in one session.** Hooks do not load there. `/pilot` stops at the start and prints one command per repo.

### 8. Slim the templates

The command templates are about 40,500 words, the lifecycle templates 25,300 and the hook templates 11,900. 28 of 67 recent plugin commits were about push rules or gates.

- **Try before cutting.** Write a short `/code` that states the outcome, the checks and the limits, and leaves the method to the model. Run it and the current one on the same five real tasks. Compare cost, questions asked, rework, and what review found.
- **Keep** what a hook or script enforces and what a measured failure paid for. **Cut** text that tells the model how to do what it now does unprompted.
- **From now on** a change to a template removes at least as many words as it adds.

**Done when** the short version is no worse on rework and findings. Otherwise the text stays, and this section records why.

## Order

1. The preparation above.
2. Change 4 by hand in the projects, and the test in change 6. Neither touches a template, so both can start before the preparation is finished.
3. Changes 3, 2 and 1, in that order, tried in one project through a pull request before any other project upgrades.
4. Change 7.
5. Change 5, project by project, when no old branch is left.
6. Change 8.

Each change ships with its contract line, README text and upgrade step, as the contract requires.

## Decisions for the owner

Each has a recommendation, which stands unless changed.

| Decision | Recommendation |
|---|---|
| Pull requests in every project, or only where a push deploys? | Every project. One path is simpler, and it is what makes parallel work safe. |
| May a run merge low-risk pull requests itself? | Not yet. Decide after change 4 has run on real pull requests. Auth, migrations and production always stay with a person. |
| May a run take its own recommendation on a reversible choice nobody answered? | Yes, listed at the end with what would undo it. |
| May a scheduled cloud run start without a usage figure? | Yes, when the schedule carries `--max-tasks`. |
| Does a typed goal continue past the default `max_tasks`? | Yes. Budget, allowance and safety stops still end it. |

## Not proposed

- **Secrets in cloud sessions.** A check that needs one stays blocked.
- **A run that edits two repos.**
- **Automatic production deploys.**
