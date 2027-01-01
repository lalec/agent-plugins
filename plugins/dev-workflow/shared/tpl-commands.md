# Command Templates

Substitute `<PROJECT>` with the project name and `<PREFIX>` with the chosen prefix derived in Phase 1.

Claude Code only. Each entry point is a **skill**: `.claude/skills/<name>/SKILL.md` creates `/<name>` exactly as a command file did, and gains a `references/` directory for the protocol text a run reads only at the step that needs it. Frontmatter carries `name:` and `description:`; `$ARGUMENTS` is the placeholder. Project-owned commands may stay in `.claude/commands/`; every discovery scan reads both homes.

---

## § /code — skills/code/SKILL.md

```markdown
---
name: code
description: Implement a feature through the full <PREFIX>-dev → <PREFIX>-qa → <PREFIX>-pm delivery workflow
---

# Feature Implementation

**Usage:** `/code <description>` — the Step 0.5 gate states what will be verified and asks whether to ship after sign-off. `--prod` pre-answers Ship; `--no-push` pre-answers Hold and skips the close-out push; `--regression full|smart` pins the test scope that is otherwise resolved from the change itself.

**Examples:**
- `/code add export to CSV button on assessment list`
- `/code change pipeline phases status indication`
- `/code <description> --prod`

## Gate policy (governs every AskUserQuestion in this command)

If a question times out unanswered — the timeout is the user's own `askUserQuestionTimeout` setting, and it does fire: three times in one project in one week, after 300 s, each time with the user away. So **before asking, save what the run has in hand** where the next session can read it — a committed file, or a folder under `.claude/handovers/` named for the command (the folder's top level holds run handovers only) — never only in a scratch directory a new session cannot see; a question that times out must leave a state someone can pick up. A lane that must run unattended still **asks nothing** (`/pilot`'s standing mission; a loop's later firings, which inherit the first firing's answer): a timeout is not a way to run unattended. What follows governs a timeout — split by risk:
- **Reversible** (confirm, ship choice, UAT-defer): proceed with the recommended default and label every downstream record `auto-selected on timeout — not user-confirmed` (handoffs, delivery log, final report). **Never present a timeout as user consent** — not to a subagent, not in a log, not in the report.
- **Irreversible** (prod deploy; any push that fires a prod CI deploy): **park** — do not proceed and do not decide. End the turn stating exactly what awaits confirmation and how to resume; on the user's next message, resume from the parked step. Park only after actually asking at the moment of the irreversible action — never skip the ask because an earlier, unrelated gate timed out; the user may have returned.

## Step 0 — Flags + entry hygiene

**Flag parse (first):** if `$ARGUMENTS` contains `--agents <model>`, set `agents_model` (passed on every subagent dispatch; default none — each agent file's own Sonnet applies); if it contains `--prod`, set `ship_mode = prod`; if it contains `--no-push`, set `ship_mode = hold` and `no_push = true`. If it contains `--regression full` or `--regression smart`, pin `regression_mode` to that value. Strip every flag from the task description used in every step below. If no ship flag is present, `ship_mode` is decided by the Ship question in the Step 0.5 gate; if no `--regression` flag is present, `regression_mode` is `auto` and the scope is resolved from the change itself (Step 0.5).

**Entry hygiene:** run `git status --porcelain` and `git rev-list --count @{upstream}..HEAD` (report "no upstream" rather than failing when the branch has none). If the count is non-zero, say so in one line with the reason if you can see it — held commits are work that already passed review and is waiting on a decision, and **nothing else raises them**: a close-out's Open row dies with its session, and entry hygiene is the only step that runs before every task. Report, do not gate; if the held set overlaps the paths this task will touch, say that too, because the task is about to build on unshipped work. **Say it first when a held commit is live**: a `docs/project-log.md` entry whose hash is in that held set and whose `**Deployed:**` line names a prod env means production runs code the remote does not have, so the next deploy from the pushed branch silently reverts it — the line names the push that closes the gap. Measured: a prod Lambda ran ~100 held commits through a cross-repo cutover, and both sessions had to remember by hand not to redeploy over it. If tracked files are already dirty, stash the pre-existing WIP **now** with a named stash (`git stash push -m "preexisting-wip"`), tell the user, and restore it in the close-out step — the pre-handoff gate blocks the qa spawn on any dirty tree, so deferring the stash just moves the failure mid-pipeline. If the WIP overlaps paths this task will touch, do not stash it blind — tell the user and run `/tidy` scoped to the overlapping paths first, then resume here.

**Open deferrals:** run `python3 .claude/graph/graph.py open-deferrals` and, if it returns anything, **split what comes back into three buckets before reporting it**: (1) a deferral whose `reason` names a *structural* fact — a component that only ships to prod, a journey that ends on a schedule, a cost- or quota-bound external call — can never be closed by a local run and is **counted, not listed** ("58 structurally unprovable: the worker declares no non-prod env, image generation is quota-bound"); (2) everything else with a reason is **closable** and gets listed; (3) a row with **no reason at all** is **unclassified** — counted separately and labelled as written before reasons were required. Never guess which of the first two an unclassified row belongs to: the text was never written and is not recoverable, so a guess would either inflate the backlog you act on or hide work in the count you ignore. New deferrals all carry a reason, so this bucket only shrinks. Without the split the list grows without bound as the same two facts re-defer on every task, and a number nobody reads is the same as no report at all. Then list the closable ones for the user in one line — these are verifications that are still unproven and nothing has passed since: either an earlier task formally deferred them, or a run recorded them `blocked` (which is what the vacuous-pass rule mandates when the assertion never got exercised). A blocked row carries its `reason` — the trigger that would close it — so quote that, not just the name. This read is the reason a deferral is an Emerged row at close-out rather than something the user has to hold: the three lanes that can discharge one — `/code`, `/fix`, `/pilot` — all open with it. Report, do not gate — **with one exception: if the same *fixable* blocker is named by 3+ open deferrals, or any single verification has been deferred 3+ times, say so and ask whether to fix the blocker first.** Repeated deferrals of that kind are not a backlog, they are one missing capability (usually a test environment) charging rent on every task that follows; five checks deferred across three deploys is how a feature ships unwalked. **Fixable means someone could build it** — seed data, an auth strategy, a `stack:` block, a missing non-prod env. A structural fact is not a blocker to escalate: a component that only ships to prod, or a journey that ends on a schedule, will produce deferrals forever and asking every third run is noise, not signal. Those are discharged by the post-deploy prod walk and by triggered follow-ups respectively — count them, never nag about them. Skip silently if the script is absent or exits non-zero. (Cheap by design — a few lines of output, not a file read; the Step 0.5 gate stays read-free.) Only the lanes that can turn a `blocked` into a `pass` run this read — `/code`, `/fix`, `/pilot`. `/tweak`, `/wrap`, `/revert` and `/tidy` persist no typed verifications and could not discharge one, so listing them there would be noise the user cannot act on.

**Advisories:** run `python3 .claude/skills/<PREFIX>-review/scripts/watch.py refresh --if-older --background` (detached — it never waits on the network) and print `python3 .claude/skills/<PREFIX>-review/scripts/watch.py open --line` as one line. A critical in it is reported, never worked inside this task: the task's scope is what was asked, and the fix is its own task — `/pilot` takes it first, or `/audit` files it.

**Plan shortcut:** if the session contains a just-approved plan covering this task **and that plan carries its own Verification / Acceptance section**, plan approval was the confirmation — omit the Confirm question from the Step 0.5 gate. Both halves are required: Confirm is the only place the derived verifications are shown, so omitting it on a plan that never stated an end state would ship a set the user has never seen — and with `--prod` or `--no-push` also pre-answering Ship, the gate would fall to zero questions.

## Step 0.5 — Single gate: confirm the plan of record

**Read-free step — do NOT read `custom-tests.yaml`, `test-commands.md`, or any reference file here.**

First write the **acceptance statement**: one sentence naming the end state in the user's terms — who does what, and where they end up. State the outcome, not the change. *"A user picks a look in the gallery and lands on the generate step with a pack built from it"* — never *"the gallery selection has a visible outcome"*. When the task names only a symptom ("clicking it does nothing"), the acceptance statement is the journey that symptom sits in: ask what the click is *for*, and say where it ends. Derive it from whichever source applies:
- **A plan exists** (the current session has a just-approved plan with a *Verification* / *Acceptance* section): the plan's outcome is the acceptance statement.
- **No plan** (e.g. `/code` invoked first thing in a fresh context): infer it from the task (`$ARGUMENTS`, with any flags already stripped) — the default fallback whenever no plan is in context.

Then derive 2–3 **verifications** *from that statement*. Each must be a clause of the acceptance statement — never an independent thought about the diff. A plan's lines describe *how it's proven*; restate each as *what must hold* so it reads as a regression invariant.

| Part of the acceptance statement | Type |
|---|---|
| The end state the user lands on | **E2E** — mandatory |
| Each boundary the journey crosses (UI → API, API → stored data) | **Integration** |
| Each surface the user acts on | **UX** |

**The end-state verification is not optional, and it is the one that proves the feature.** A set that checks every hop but not where the user lands passes while the journey dead-ends — a button that exists, is clickable, and leads nowhere. If nothing covers the last step of the statement, the *set* is wrong; fix it before asking. This is the whole point of deriving from an acceptance statement rather than from the diff: the diff cannot tell you the journey has an end.

**You derive the set — the user does not assemble it.** The gate states what will be verified and the free-text reply amends it; there is no pick-list, because choosing between checks you just derived is work the user should not have to do, and a picker invites dropping the end state one option at a time.

**No behavioral surface is the only exemption.** A task that changes nothing a user or caller can observe (docs, comments, a rename with no observable effect) derives an empty set — then say so **and name why** in the Confirm text, so an empty set is a visible claim rather than a silent omission. Anything that changes behavior has an end state; "no check came to mind" is not the same fact as "there is nothing to check".

Then ask in **one AskUserQuestion call** (at most two questions) — one gate interaction, so an AFK timeout costs the configured wait once for the whole run:

1. **Confirm** (omit this question only when the plan shortcut applies):
   - question: the plan of record, on its own lines —
     ```
     Done means: <the acceptance statement>.
     Verifying: <assert> (E2E) · <assert> (Integration) · <assert> (UX)
     Regression: <"resolved after implementation, from the paths actually changed" | "full — pinned by --regression" | "smart — pinned by --regression">
     Proceed?
     ```
     With an empty set, the `Verifying:` line reads `nothing — <why this task has no behavioral surface>`. Leading with the end state is the point: this is the user's chance to correct the *goal*, which is cheap here and expensive after dev has built to the wrong one.
   - header: "Confirm"
   - options:
     - label: "Yes, proceed (Recommended)" — description: "Run the full <PREFIX>-dev → <PREFIX>-qa → <PREFIX>-pm pipeline and verify exactly the checks above"
     - label: "No, cancel" — description: "Stop here, do not implement"
2. **Ship** (omit when `--prod` or `--no-push` already decided it, and in a cloud session, where Ship is always Hold: `<PREFIX>-deploy` § Cloud session):
   - question: "Ship after QA sign-off?"
   - header: "Ship"
   - options:
     - label: "Ship (Recommended)" — description: "After a clean sign-off, deploy/push to prod at close-out without asking again. On projects where push fires prod CI, shipping = prod deploy."
     - label: "Hold at UAT" — description: "End committed but not pushed/deployed; ship later with --prod or by asking"

Branch on the answers:
- Confirm = **Yes** or **timeout** → the stated set is the set. Gate policy: reversible — proceed on the recommended defaults, **except Ship, whose timeout default is always Hold** (shipping needs a real answer; holding is free to reverse), labeled `auto-selected on timeout — not user-confirmed`. Silence is acceptance *only because the set was shown* — which is why the plan shortcut may never omit Confirm on a plan that stated no end state.
- Confirm = **No, cancel** → tell the user it was cancelled and stop (discard the other answers).
- Confirm = **Other / custom input** → read the reply as exactly one of the rows below. When it could be read two ways, take the **earliest** matching row: re-asking costs one interaction, building to the wrong end state costs a pipeline.

| The free-text reply… | Do |
|---|---|
| restates the goal or the end state | it is the **new acceptance statement** — re-derive the whole set from it, restate, and re-ask the gate **once** |
| names, replaces, or removes checks | amend the set, then proceed without re-asking. The end-state rule still binds: if the amendment leaves the last step of the statement uncovered, say so and put a check back |
| names test scope ("run full regression", "smoke only") | pin `regression_mode` to it and proceed |
| declines automated verification ("I'll verify live") | the UAT-only path below |

**Honor the user's answer.** A free-text reply that declines automated verification ("I'll verify live", "I'll test by eye") is a decision: record this task as `UAT-only`, capture nothing, and skip Step 1.5 — do not persist synthesized entries against the user's stated intent.

Hold the resulting `{assert, type}` pairs in context — **do not write or commit anything yet**. For a verification the user supplied in free text, infer `type` from the wording (**UX** (frontend only) · **Integration** (backend: endpoint or stored data) · **E2E** (a UI action with a backend effect)).

**Regression scope is not asked here, and not decided here.** At this point <PREFIX>-dev has not run, so there is no changed-path list and any answer would be a guess about a diff that does not exist yet. Carry the value pinned by `--regression`, else the default `regression_mode: auto`:
- `auto` authorizes `<PREFIX>-test` to resolve the scope **once**, from the paths dev actually changed (see `<PREFIX>-test` → *Regression scope*). It resolves to `smart`, possibly widened by named priors — **`auto` can never become `full`.** That is not a detail: `full` is an order-of-magnitude decision, and twice now a run reached it without anyone asking for it, once for a ten-line change, once because the file it touched was covered by a check that had been blocked for weeks. Both times a weekly allowance went with it. The resolved value and its reason come back on the qa handoff's `Tests:` line.
- **`full` is reachable only by a person typing `--regression full`, and it is priced before it runs.** When the flag is present, say in the Confirm question what it costs — `full` measured **8–17×** a `smart` run of the same size, and a `smart` 10-task mission measured 714M tokens — so the number is in front of the person who typed it. No flag, no `full`: an agent may report that it *would* widen and why, and that report is a line in the handoff, never a scope it took.
- A **pinned** value binds in **both directions** — nothing downstream may widen it and nothing may narrow it (see `<PREFIX>-test` Rules — a full unit-suite re-run is not a permissible "superset").

Capture the Ship answer as `ship_mode` = `prod` (Ship) or `hold`. A user-answered **Ship** is standing consent for the close-out — but it is conditional, and the conditions are verified mechanically at Step 4: it collapses back to a fresh ask if the run wasn't clean.

## Steps 1–3 — Implement · Review & Test · Log & Docs

Read `.claude/skills/code/references/pipeline.md` now and run its Steps 1, 1.5, 1.7, 2 and 3 exactly as written — the dev, qa and pm prompt shapes, the salvage protocol, the verification persist, the stack step, and the pre-grounding pack. That file is the pipeline every lane shares (`/fix` and `/pilot` run the same steps from the same file), so a change to how the agents are dispatched is made there once.

## Step 4 — Deploy to prod (only if `ship_mode: prod`)

Run only if `ship_mode = prod` (from the `--prod` flag or the Step 0.5 Ship answer). After <PREFIX>-pm has logged, use the `<PREFIX>-review` skill § Before ship — a hold deploys nothing: finish at UAT and report it as a Status row naming the held items' roadmap ids. Then invoke the `<PREFIX>-deploy` skill **here at the top level** (not via a subagent) with args `target=prod`. The order is fixed: the `security-gate.sh` hook refuses a prod deploy call until § Before ship has passed, and it runs before the deploy skill loads, so the skill cannot run that check itself. It runs the fill-in pass, builds the gate context, and gates via `AskUserQuestion` — which works because this is the top level. Running after sign-off and any retest loop means it deploys the final, signed-off code.

**Pre-authorization.** If the user answered **Ship** at the Step 0.5 gate (not a timeout default), pass `preauth: user shipped at Step 0.5` to the skill **only when all of these hold** — verified now, not assumed:
- QA status is `signed-off`, or `signed-off-with-deferrals` where the deferral was **user-confirmed** (not auto-accepted on timeout);
- no gate in this run was auto-decided on timeout;
- the commits being shipped are exactly the reviewed set (nothing landed after QA's sign-off except the capture/log commits).

When any condition fails — or Ship was a timeout default — the skill gates normally (ask; on no answer it returns `gate: unanswered — parked` → park per the Gate policy; never decide a prod deploy on the user's behalf). If no `prod` env is declared or the user declines, report that and finish at UAT.

**Prod walk (run when Step 2 carried a `prod-walk:`, or when any prod-only deferral covers what this deploy just shipped).** After the deploy succeeds, walk the acceptance statement against prod **here at the top level** and report where it lands — the same end-to-end trace qa would have run, against the only environment that can host it. This is the whole point of the prod-only branch: a project that cannot prove a journey before shipping proves it immediately after, using the access this pipeline already has. Handing the user a checklist for a flow you can reach yourself is not a verification, and "I have prod access but asked you to click it" is the failure this step closes. Record the outcome in the scorecard and update the verification's `last:` accordingly — pass discharges it, failure opens a `/fix` with the journey as its acceptance statement. If prod genuinely cannot be reached from here (no credentials, human-only auth), say so explicitly and name what the user must click — a checklist is the fallback, never the default.

**Then drain what this deploy made provable.** A prod-only check is discharged by *a* prod deploy, not only by the task that first deferred it — so on a project that habitually holds at UAT, those checks accumulate forever while every `--prod` run walks one and leaves the rest. Run `python3 .claude/graph/graph.py blast <the paths this deploy shipped>` and walk every still-open prod-only deferral it returns, exactly as above. **The shipped paths are the bound** — do not walk the whole backlog, and never re-walk a check this deploy could not have affected. Report the ones you walked and the count still carried; if the graph is unavailable, walk only this task's carry and say the sweep was skipped.

## Step 5 — Close out: push + verified scorecard

Runs on every completion, regardless of `ship_mode`.

**(a) Push.** Skip if `no_push` or no remote is configured. Resolve the push policy via the `<PREFIX>-deploy` skill § Push policy (in a cloud session it ends in a pull request, and the prod questions below do not arise): if pushing the current branch fires a prod CI deploy, pushing IS shipping — push only if Step 4 ran and its gate (or pre-authorization) approved; otherwise ask now (irreversible gate — ask at this moment even if an earlier gate timed out; park only if this ask goes unanswered). If push does not trigger prod, push now. A `push: held — security review` result is not pushed (`<PREFIX>-review` § Before ship): report it as a Status row naming the held items' roadmap ids, or the slot for `security scan errored: <slot>` — never retry around it. When the push asks the user about security signals, the answer is theirs: a refusal is a Status row `push refused — security signals` naming each, never retried.

**(b) Scorecard.** Verify each fact against reality — never echo handoff claims:

| Fact | Evidence |
|---|---|
| Committed | `git log --oneline -5` shows the feature + capture + log commits |
| Pushed | `git rev-list --count @{upstream}..HEAD` → 0, or "not pushed — <reason>" |
| Deployed | curl the env url/health from the dev handoff (2xx), or "no deployable env" |
| Security | the `scan.py status --one-line` summary the deploy skill returned — slots ran, empty, errored · new findings decided, held; an empty slot shows here and holds nothing |
| Logged | new entry present at top of `docs/project-log.md` (grep the title) |
| Docs | pm handoff `Docs:` field; spot-check the file if `updated` |
| Ref sync | `Reference Sync:` fields from all three handoffs |

**(c) Restore stashed WIP.** If pre-existing WIP was stashed at Step 0, `git stash pop` it now and confirm it restored cleanly; report any conflict instead of resolving it silently.


## Done — the close-out report

Read `.claude/skills/code/references/close-out.md` now and report exactly as it says: five blocks, the closed status vocabulary, the one placement test, the closing line derived from Open. Every other lane cites that file, so the shape is defined once.
```

---

## § /fix — skills/fix/SKILL.md

```markdown
---
name: fix
description: Investigate and fix a bug or performance issue through <PREFIX>-debug → <PREFIX>-dev → <PREFIX>-qa → <PREFIX>-pm
---

# Bug Fix

**Usage:** `/fix <description>` — the Step 0.5 gate states what will be verified and asks whether to ship after sign-off. `--prod` pre-answers Ship; `--no-push` pre-answers Hold and skips the close-out push; `--regression full|smart` pins the test scope that is otherwise resolved from the change itself.

**Examples:**
- `/fix pipeline table takes too long to load`
- `/fix assessment status stuck on running after completion`
- `/fix <description> --prod`

## How this lane runs

`/fix` is `/code` with an investigation in front and bug-shaped wording. Read `.claude/skills/code/SKILL.md` and run its **Gate policy, Step 0 and Step 0.5** exactly as written, then `.claude/skills/code/references/pipeline.md` **Steps 1–3** and the code skill's **Steps 4–5 and Done**, applying only the differences below. Nothing else about the lane changes, and nothing here is restated — a rule that lives in both files is a bug.

**Differences, in pipeline order:**

1. **Flags** (Step 0) — same set as `/code`.
2. **Acceptance statement** (Step 0.5) — replace the first paragraph of the derivation with this one:

First write the **acceptance statement**: one sentence naming the end state in the user's terms — who does what, and where they end up. **A bug report names a symptom; the acceptance statement names the journey that symptom sits in.** "Clicking them does nothing" is a broken step, not a goal — the goal is *"a user picks a look in the gallery and lands on the generate step with a pack built from it"*. Fixing only the reported symptom is how a run ends with the click working and the journey still dead-ending: ask what the broken step is *for*, and state where it ends. Derive it from whichever source applies:
- **A plan exists** (the current session has a just-approved plan with a *Verification* / *Acceptance* section): the plan's outcome is the acceptance statement.
- **No plan** (e.g. `/fix` invoked first thing in a fresh context): infer it from the task (`$ARGUMENTS`, with any flags already stripped) — the default fallback whenever no plan is in context.

3. **Confirm question** (Step 0.5) — the question ends `Investigate and fix?`; options are `Yes, proceed (Recommended)` — "Run <PREFIX>-debug root cause analysis, then fix through the full pipeline and verify exactly the checks above" — and `No, cancel` — "Stop here, do not investigate". On cancel, tell the user the fix was cancelled and stop.
4. **Investigate first** — before pipeline Step 1, run this step at the top level:

## Step 1 — Investigate (<PREFIX>-debug)

Use the <PREFIX>-debug skill to investigate the root cause before any code is written.

Invoke the `<PREFIX>-debug` skill, then analyze the following bug or performance issue in <PROJECT>: $ARGUMENTS

Complete all four phases:
1. Root Cause Investigation — read errors, reproduce, check recent changes, gather evidence
2. Pattern Analysis — find working examples, compare, identify differences
3. Hypothesis and Testing — form theory, test minimally, verify
4. Hand off to the dev step (pipeline Step 1) with root cause clearly identified

Do NOT write any fix until Phase 1–3 are complete.

5. **Dev prompt** (pipeline Step 1) — open it with:

    Fix the following in <PROJECT>: $ARGUMENTS
    Root cause has already been investigated — implement the fix.
    Complete the full <PREFIX>-dev workflow (domain skills, implement, deploy, Reference Sync).
    Done means: <the acceptance statement from Step 0.5> — this is the task, not the diff that
    approaches it. The journey's last step must be reachable by a user before you report complete.
    A bug report names a symptom; the statement names the state the user should end in. Removing the
    symptom without reaching that state is not a fix.
    Verifications (these must hold when done): <the verifications captured in Step 0.5, or "none">

6. **QA prompt** (pipeline Step 2) — add to its acceptance-statement paragraph:

    sign-off; the assertions are evidence for the statement, never a substitute for it. The original
    symptom being gone is not the same as the end state being reached — check the latter.

7. **Scorecard** (Step 5) — the `Committed` row reads `git log --oneline -5` shows the fix + capture + log commits.
8. **Done** — report per `.claude/skills/code/references/close-out.md`. The Status rows for deploy / push / log / docs / ref-sync are the Step 5 scorecard facts, each checked against reality there. The root cause `<PREFIX>-debug` found belongs in the Verdict line — one clause, so the user knows what broke, not how it was traced. Ship state, a serve-env started at pipeline Step 1.7, a regression scope the pipeline worked out, any children qa fanned out to, an undischarged `prod-walk:`, and a `UAT-only` task are handled exactly as in `.claude/skills/code/references/close-out.md` — including that the first three are Status rows, not Open ones.
```

---

## § /pilot — skills/pilot/SKILL.md

```markdown
---
name: pilot
description: Autonomous multi-task run — decompose a goal into tasks, route each through the right lane (full pipeline or tweak), and work unattended until the goal is met. One up-front gate, no mid-run questions, single batched close-out. With no goal it runs the standing mission — whatever the project's own stores say needs doing next.
whats-up-store:
  reads: .claude/pilot/last-run.json — the newest run's marker (ts, mode, verdict, runnable_left) — .claude/pilot/running, present while a run is in flight, and `bash ~/.claude/usage-snapshot.sh --read`, the allowance figures a run reads before starting work
  healthy: last-run.json absent → n/a (no run has happened yet); else its verdict is not `failed` and either its ts is within 2 h, or its runnable_left is 0 **and the roadmap and unproven-work stores this reader just read are themselves empty** — a marker's 0 is a claim about the moment it was written, and work landing since is exactly when a loop that stopped firing still reports healthy, which is the failure this store exists to name. Also, `usage-snapshot.sh --read` prints a figure rather than `unknown` for at least one window — an `unknown` from a session that has been working means the status-line wrapper that keeps the figures current has come undone, so every run from now on reports its allowance as unknown, correctly and forever, and nobody notices; `Next` is the install step that re-wires it. Read it **from a session that has done work**, since a brand-new one legitimately has no figures yet. Nothing gates on this, here or anywhere — a check-in is simply where a person is present to fix it
  live: .claude/pilot/running present, under 6 h old, and not older than .claude/pilot/limit-hit from the same session — a marker the limit-mark.sh hook has outdated is a run the allowance killed, reported as `killed by <error_type> at <ts> — resumes on the next /pilot in that session`, never as busy
  when-bad: degraded
---

# Pilot

**Usage:** `/pilot <goal>` — a batch of work (e.g. open roadmap items matching a filter) or a target state to reach (improve an area until measurable criteria pass). **`/pilot` alone runs the standing mission**: the task list is what `/whats-up` would report, ranked. **A run never starts a loop itself** — no `/loop`, `CronCreate` or `ScheduleWakeup`, except the one wake-up at a 5-hour reset (Step 2); a loop is something you type, and `/whats-up` prints its line for you (measured: the empty firings on two installs, 77 of 95 and 12 of 21, all came from loops a run had started). If you type one, **use a fixed interval, never the self-paced form**: a self-paced loop's only heartbeat is the wake its last turn scheduled, so when that turn is refused at the usage limit nothing is left to fire and the loop dies until a person returns; a fixed interval fires regardless, fails cheaply while the window is spent, and picks the mission back up on the first firing after the reset. Flags: `--max-tasks N` caps the run (default 10 on the standing mission, none on a goal or `--items`, which run until nothing they cover is left; on the standing mission a cap equal to `/whats-up`'s executable Open rows runs exactly the unfinished business and none of the backlog, which is how its `All:` line is built); `--items <id>,<id>` runs exactly those roadmap items (how `/roadmap` hands over a set); `--gates [<name>,<name>]` re-measures parked verdicts and settles them (all of them, or just the named ones); `--deferrals [<name>,<name>]` re-walks blocked or deferred verifications (all of them, or just the named ones); `--prod` pre-answers Ship; `--no-push` pre-answers Hold and skips the close-out push; `--grant <unit>=<N>` (repeatable) pre-answers Budget for a metered lane; `--regression full|auto` opts the whole mission out of the fixed `smart` scope.

**Examples:**
- `/pilot` — the standing mission: finish what is started, re-walk what became provable, close what died, then the ranked backlog
- `/loop 30m /pilot --max-tasks 1` — the same, every half hour, in a session you leave open; a firing that lands mid-tick declines on the run marker and the next one continues
- `/pilot implement all open roadmap items`
- `/pilot work through the high-priority roadmap items --max-tasks 5`
- `/pilot --gates` — re-measure every parked verdict, close the dead ones, batch the rest
- `/pilot improve <area> until <measurable criteria> --prod`

**Running toward a goal.** Claude Code's `/goal` is the outer loop a person types; this command is what each of its turns runs. The recipe: `/goal <condition the report can show> — each turn run /pilot --max-tasks 1 --unattended; stop when the report says runnable rows left: 0 or budget spent`. The evaluator reads only the transcript, which is why every mission report ends with those two lines verbatim; the weekly budget, the stop file and the context ladder (Step 2) are what make a goal safe to leave running for days.

## Autonomy contract

After the single Step 1 gate, the run is unattended until close-out:
- A run is **unattended** when `--unattended` was passed or no goal and no store flag made it the standing mission — one property, decided by the caller, never inferred: a loop firing is indistinguishable from a typed prompt, and no gate timeout has ever fired to infer it from. Everything else that keys on it (the ladder's agent column, the `[large]` skip, Ship held) follows from that flag. Unattended is a property of the run, decided once at the gate, and two rules key on it — what the run may conclude (the ladder in Step 2) and which questions reach a person at close-out (Step 3 `(a0)`). Which model a subagent runs on does not: that is the item's `**Complexity:**` tag, attended or not (Step 2, *Models*).
- Reversible decisions are made autonomously with the recommended default and labeled `auto-decided (pilot run — not user-confirmed)` in every downstream record — never presented as user consent; in the delivery log's `**Decisions:**` line the provenance token for any of them is exactly `pilot-auto`, never a paraphrase such as `measured` or `auto`, because `open-gates` and the log's checklist compare that word. This extends to **concluding an open claim**: a task that re-measures one states a verdict from the ladder in Step 2, and the run itself concludes every verdict that takes no irreversible action. What separates the two is not who raised the question but what the answer does.
- Irreversible actions (prod deploy; any push that fires prod CI) never happen mid-run — they are deferred to close-out: a prod deploy gates there per the `/code` Gate policy, and a push that would fire prod CI without that deploy's approval is parked as an Open row, never asked.
- The user may interrupt at any time; on their next message, resume from the current task using the mission state in context.

## Step 0 — Flags + entry hygiene

Read `.claude/skills/pilot/references/start.md` now and run it: the flag parse, one run at a time (the marker and the run record), entry hygiene, open deferrals and gates, the allowance read, how the run keeps going, and the keep-awake hold.

## Step 1 — Mission plan + single gate

Read `.claude/skills/pilot/references/plan.md` now and run it: route every item a goal covers (`references/scope.md`), decompose the task list from its source, derive each task's acceptance statement, verifications and lane, split broad tasks, then the one gate — on `--items` only what the scope found missing, and none on `--unattended` and the standing mission.

## Step 2 — The loop

Read `.claude/skills/pilot/references/loop.md` now and keep it for the whole run: the stop rules between tasks, the weekly budget, the context ladder, the models, the three lanes, and progress + re-plan.

## After a compaction

A compaction leaves a summary where the transcript was and re-attaches this file — whole only while it stays under 20,000 characters, which is why it is short — but none of the references above. So the first thing after one, before any other step: invoke the `proceed` skill on the newest `.claude/handovers/` file (files win over the handover, the handover wins over the summary), then read `.claude/skills/pilot/references/loop.md` again and continue the task list under it. Measured: two runs went on after a compaction with this file cut at 20,000 characters, the cut falling inside Step 1, so the stop rules, the context ladder and the close-out were gone and no `proceed` was ever invoked. That is why this file stays short and the steps live in references.

## Step 3 — Close out (once per mission) and the mission report

Read `.claude/skills/pilot/references/close-out.md` now and run it: apply-or-park, prod deploy and walk, the one docs sync, push, the evidence-verified scorecard, the run marker, then the mission report per `.claude/skills/code/references/close-out.md`.
```

---

## § /code — references/pipeline.md

The shared pipeline body — Steps 1–3 of `/code`, run verbatim by `/code`, by `/fix` after its investigate step, and by `/pilot`'s pipeline lane. Not a skill: a reference file the three entry points read at the step that needs it, so none of them carries it in its own body.

```markdown
# Pipeline — Steps 1–3

Step numbers here are the ones `/code`, `/fix` and `/pilot` cite (`/code` Step 1.5 means this file's Step 1.5). **Models:** pass no `model` on any Agent dispatch unless the caller set `agents_model` (`--agents`) or the task's roadmap item says `**Complexity:** hard` (then dev and qa get the session model); every agent file carries `model: sonnet` and the orchestrator stays on the session model. `/fix` applies the substitutions its own SKILL.md lists; `/pilot` replaces every mid-run AskUserQuestion with the autonomous branch its lane (a) states.

## Step 1 — Implement (<PREFIX>-dev)

Task:
  subagent_type: <PREFIX>-dev
  prompt: |
    Implement the following for <PROJECT>: $ARGUMENTS
    Complete the full <PREFIX>-dev workflow (domain skills, implement, deploy, Reference Sync).
    Done means: <the acceptance statement from Step 0.5> — this is the task, not the diff that
    approaches it. The journey's last step must be reachable by a user before you report complete.
    Verifications (these must hold when done): <the verifications captured in Step 0.5, or "none">

While the agent runs, do **not** edit governed source files at the top level — concurrent writers make QA's diff unattributable.

**Salvage protocol (applies to every subagent in this command):** if an agent returns **anything that is not a `## Handoff` block** — it died (watchdog kill, session limit, API error) **or** it ended its turn with an interim/progress status — do not absorb its role at the top level. **An agent that has not returned is running, however long it has been**: its transcript size, its silence and the clock are not signals — the transcript is written at the end, and a QA fanning out children is quiet for hours — so only a return without a handoff triggers this protocol, and a loop firing that lands mid-task declines and waits (a firing once "resumed" a QA that was mid-walk, judged dead from a 161-byte transcript). Inspect `git status` / `git log` to see what landed, then resume with a salvage prompt naming what is already done and which contract steps remain (quality checks, deploy, Reference Sync, commit, handoff). **The two resume mechanisms are not interchangeable — they differ in control flow, not just in cost:**

- **SendMessage — preferred.** It preserves the agent's context, so a fix round returns a delta instead of re-deriving the task. But resuming a completed agent **always runs detached**: the call returns immediately saying it resumed in the background, and *that return is not a status* — it reports nothing about the work. Do not read it as progress, do not act on it, and never forward it as an interim update. **End the turn.** The real result arrives later as a task notification, and only the `## Handoff` inside it counts. Waiting through this on the same turn is impossible; that is the mechanism, not a failure.
- **Re-spawn (`Agent`, `run_in_background: false`).** Blocks in-turn and hands back the handoff directly, but the fresh agent re-reads its way back to the current state. Use it when the agent's context is not worth preserving, or its transcript is unusable.

The trap is that SendMessage's immediate return looks exactly like the interim return this protocol treats as a stall — so a top level that "checks the result" after resuming re-triggers salvage on an agent that is working fine, or reports a parked step as done. Resume, then wait for the notification; never infer state from the resume call itself. A salvaged completion counts as `Status: complete` for the steps below.

A **parked** agent is the failure mode to watch for, because nothing announces it: an agent that backgrounds a long wait (a deploy watch, a poll loop) and returns control cannot be woken by that task — its completion notification is delivered here, to the top level, not to the dormant agent. So an interim return is never "still working"; it is a stalled step. Treat the missing `## Handoff` as the trigger and resume the agent. If the outstanding work is a wait, own the wait here and hand the result to the resumed agent — this is the same reason gates and the verification stack live at the top level: **only the top level has the channel** (to the user, to a held server, to an async completion).

## Step 1.5 — Persist captured verifications

Run unless the task was recorded `UAT-only` or the derived set was empty (no behavioral surface) — and only once <PREFIX>-dev has finished — `Status: complete` or a salvaged completion (captured verifications must never be lost to an agent death). If dev blocked, skip — nothing is written.

For each captured `{assert, type}`, append an entry to `.claude/skills/<PREFIX>-test/references/custom-tests.yaml`:
- `name` — auto-slug from the verification
- `added` — today's date
- `task` — `$ARGUMENTS`, written as a **single-quoted** YAML scalar (double any internal `'`) so colons / braces / double-quotes in the description can't break parsing
- `assert` — the sentence, also **single-quoted** (double any internal `'`). Keep it **symbolic**: reference behavior and configured values ("matches the configured tolerance"), never volatile constants copied from code — those rot within days and QA then wastes a cycle correcting them
- `type` — the inferred/confirmed type
- `paths` — the dev `## Handoff` `Files changed:` list, reduced to **behavioral surface only**: paths whose change could actually break the assertion. Exclude **documentation-only paths** (`docs/**`, `*.md` outside source trees, and any other docs-only tree this project keeps) and **workflow-internal reference/doc paths** under `.claude/**` — neither can change runtime behavior, so neither may drive prior-selection. One exception: executable source that happens to live under `.claude/` (e.g. `.claude/skills/**/scripts/**`) **is** behavioral surface and must be kept. If this reduction would leave `paths` empty, the entry is mis-anchored — name the code the assertion is actually about instead of storing the docs that described it

Commit: `test: capture verifications for <task-slug>` (the tree is clean post-dev — a clean follow-up commit). Keep the new entry `name`s to forward to Step 2.

## Step 1.7 — Ensure verification stack

Run only if verifications with type `UX` or `E2E` were captured. For each affected component (from the dev `Files changed:` paths), resolve its **first non-prod env** in `.claude/skills/<PREFIX>-deploy/references/deploy-config.yaml`:
- Env has `deploy:` (ship-env) → nothing to do; <PREFIX>-dev already deployed it.
- Env has `run:` (serve-env) → start or restart it here at the top level (subagents can't hold a server), applying the env's `stack:` block if declared — env-var overrides that wire the frontend to the local backend, the `seed:` command, the `auth:` strategy (see the deploy-config schema). Then poll the url until HTTP 2xx (up to ~60s). If still unreachable, surface the output and ask the user how to proceed before spawning <PREFIX>-qa.
  **Freshness:** a server started before dev's commits is running stale code — restart it so QA tests the new code when it is this project's serve-env — listening on the env's port with its working directory inside this repo (`lsof -a -p <pid> -d cwd`) — whoever started it: this run, an earlier run killed before its clean-up, or you. A process on that port from anywhere else is never stopped (`CLAUDE.md § Shared state`): the stack is blocked, reported with its PID. A green check against a stale server is non-evidence.
- Env has `invoke:` (invoke-env) → skip it. A run-to-completion job holds no process and answers at no address, so there is nothing to start and nothing to probe — probing it reports a component down that was never up. Continue to the component's **next** non-prod env, and fall through to the row below only when none is left.
- No non-prod env → continue; <PREFIX>-test reports those verifications blocked and Step 2 handles it.

**Loopback only**: start it bound to `localhost` per the deploy-config schema's loopback rule, and once it answers confirm the listener is not on every interface — `lsof -nP -iTCP:<port> -sTCP:LISTEN` shows `127.0.0.1` or `[::1]`, never `*`; a `*` listener is stopped at once and restarted on loopback, or reported if it cannot be. Note the PID, process group and port of every server you start or restart: the pm step stops exactly those, by PID.

## Step 2 — Review & Test (<PREFIX>-qa)

After <PREFIX>-dev completes, parse its `## Handoff` block — and keep its `Roadmap:` ids: they are the Emerged rows for scope the agent tracked, and nothing else carries them out of the subagent:
- `Status: complete` → spawn <PREFIX>-qa with `mode=initial`.
- `Status: blocked` → tell the user dev blocked with `Notes:` and stop.

**Pre-ground qa and pm with one graph call.** Run `python3 .claude/graph/graph.py blast <the dev Handoff Files changed list> --ids <the roadmap ids this task carries, if any>` **once, here**, and paste its text output into the qa prompt below and the pm prompt in the next step under `Graph blast:`. It is the pack `<PREFIX>-test` (prior selection, regression scope) and `<PREFIX>-pm` (roadmap linkage) would each otherwise spend a turn querying mid-context; pasted into the prompt it sits in the part of their context that is cached. Skip the line silently if the script is absent or exits non-zero — the agents then query as they always have.

Task:
  subagent_type: <PREFIX>-qa
  prompt: |
    Run code review (<PREFIX>-review) and tests (<PREFIX>-test) for the most recent changes. mode=initial
    regression_mode: <auto | smart | full, from Step 0.5 — `auto` unless --regression pinned it>
    Graph blast: <the text output of the blast call above — omit the line when it did not run>
    Done means: <the acceptance statement from Step 0.5> — walk it end to end and report where it
    actually lands. Green on the individual checks while the journey dead-ends is a `blocked`, not a
    sign-off; the assertions are evidence for the statement, never a substitute for it.
    New verifications this task: <names from Step 1.5, or "none">
    Changed paths: <the dev Handoff `Files changed:` list>
    Sign off when quality gates pass.

After <PREFIX>-qa returns, parse its `## Handoff` block:
- `Status: signed-off` → continue to Step 3.
- `Status: signed-off-with-deferrals` → **first check what is being deferred.** Hop-level checks (a boundary, a surface) defer normally. If a deferral covers the **end state** of the acceptance statement, the journey is unproven, and what happens next depends on *why* — which `deploy-config.yaml` already answers, so read it rather than judging:
  - **A non-prod env that can answer exists** — one declaring a `url:` — and the end state still wasn't walked → the gap is fixable and is being avoided. Do not offer the deferral. Say which journey cannot be walked and what is missing (usually seed data, auth, or a `stack:` block), and ask whether to build that or stop. **This is the only case that blocks.** In a cloud session an env that must be deployed first cannot answer: defer the check per `<PREFIX>-deploy` § Cloud session.
  - **No non-prod env declares a `url:`** — the component ships only to prod, or every non-prod env it has is a job that runs to completion and answers nowhere → nothing was avoided; the project cannot prove this before shipping and never could. Carry the end-state check forward as `prod-walk: <verification name>` into Step 4 and continue. It is **not** discharged here and **not** handed to the user.
  - **The end state is triggered out-of-band** (a schedule, a webhook, an external callback) → it cannot be walked on demand at any point in this run. Defer it, but only with a **named trigger, expected observable, and where to look** (e.g. "next 03:00 run writes a summary row for yesterday; check the jobs collection"). A deferral without those three is not a deferral, it is a shrug — send it back rather than accepting it. Otherwise ask via AskUserQuestion: "QA is clean except these verifications no environment can run: `<UAT-deferred list with reasons>`. Defer to UAT and continue, or stop?" On **Defer** — carry `UAT-deferred: <names> (user-confirmed)` into the Step 3 pm prompt and continue. On timeout — reversible gate: continue, but carry `UAT-deferred: <names> (auto-accepted on timeout — not user-confirmed)`. On **Stop** — halt and report. Never re-spawn qa to relabel its handoff — the deferral status IS the sign-off vocabulary.
- `Status: blocked` whose first `Notes:` line starts `paid cap:` → no re-spawn: it is today's paid budget, not the code. Go to close-out with the task **not proven** and an Open row carrying the reason and `Next:` the same command tomorrow.
- `Status: blocked` with code-fix `Notes:` → re-spawn <PREFIX>-dev with the fix request, then on dev complete re-spawn <PREFIX>-qa with `mode=retest` (review already passed, run tests only) — the Step 2 prompt with `Changed paths:` grown by this round's `Files changed:`, and **the scope qa resolved on the first pass**, taken from its `Tests:` line, never `auto` again. Re-sending `auto` would let the scope flip mid-task, and the delivery log records one `regression=` value for the task. Repeat until signed-off or user aborts.

## Step 3 — Log & Docs (<PREFIX>-pm)

After <PREFIX>-qa signs off (either signed-off status), capture its `## Handoff` block verbatim and pass it to pm under `**QA-evidence:**`:

Task:
  subagent_type: <PREFIX>-pm
  prompt: |
    Verify QA phases ran. Write delivery log via <PREFIX>-log. Update docs if architectural changes were made.
    Feature commit: <the dev Handoff `Commit:` hash — the delivery-log hash, not any later bookkeeping commit>
    UAT-deferred: <names + how confirmed, from Step 2 — omit line if none>
    Decisions: regression=<the scope qa resolved, smart|full> (<agent|user|timeout> — `agent` when Step 0.5 carried `auto`, `user` only when --regression pinned it) · ship=<prod|hold> (<user|timeout>)<append ` · defer=accept (<user|timeout>)` when the Step 2 deferral gate ran>
    Changed paths: <the dev Handoff `Files changed:` list>
    Graph blast: <the same text pasted into the qa prompt — omit the line when it did not run>

    **QA-evidence:**
    <paste the full ## Handoff block returned by <PREFIX>-qa, verbatim>

**Then stop the verification stack.** Once pm has returned, stop every serve-env the ensure-stack step started or restarted — kill its process group and confirm its port is free. Nothing after pm needs it: the prod deploy and the prod walk run against prod, and a dev server left up keeps a seeded test user and any auth bypass reachable for as long as nobody remembers it. A server that was already running and only reused is left as found. The one exception is the user asking, in this run, to keep it up to look at it themselves — then it stays, and the Status row says so with its url.
```

---

## § /code — references/close-out.md

The close-out report contract, cited by every command that closes work. Read at close-out only.

```markdown
# Close-out report

## Done — the close-out report

**State where things stand. Do not narrate the run.** `docs/project-log.md` already records what happened; this report exists so the user can see the state of the work without reading the transcript. Every closing command reports in this shape and cites this section — `/fix`, `/wrap`, `/tweak`, `/revert`, `/tidy`, `/pilot`, `/whats-up`, `/blueprint`.

Five blocks, in this order, then one closing line, and nothing else. No preamble, no recap, no step-by-step account.

**1. Verdict** — one line: what state the work is in, and whether it needs the user.

**2. Learned** — **at most 3 bullets**, and often `None`. Admit only what changes what the reader believes or would change a decision they are about to make: a number they rely on that turns out to measure something else, a defect that passed every existing test, a surface that was being verified and did not exist. Not a recap of what was done — Status covers that — and not every interesting thing the run noticed. It sits second because it is the part that cannot be reconstructed from the diff or the log, so it must not be below the fold. **The cap is the rule that matters**: three bullets is a report, ten is the narrative this shape replaced. A finding that needs *action* is not a bullet here — it is an Open row, or a roadmap item in Emerged.

**3. Status** — one row per thing that was meant to happen or was checked:

| What | Status | Evidence |
|---|---|---|

Rows: the acceptance statement itself, each verification that ran, the deploy, the push, the security summary, the delivery log, docs, reference sync, plus the facts the run produced that need no action — a serve-env stopped after pm, a value the pipeline resolved for you. Rows that are not in a good state come first. The deploy / push / log / docs / ref-sync rows are the Step 5 scorecard facts — each one checked against reality there, never echoed from a handoff.

Every row takes one word from this closed set. Nothing else may be dressed up as a status:

| Status | Means |
|---|---|
| `needs you` | Nothing moves until a person answers or acts |
| `failed` | It ran and did not hold |
| `not done` | It was meant to happen and did not |
| `not proven` | It happened, but nothing exercised it — including a check that could not run |
| `done` | It happened, and there was nothing to check (a commit, a push, a log entry) |
| `proven` | It happened and was checked against the running system, with the evidence in the row |
| `n/a` | Does not apply here — say why in one clause |

**`done` and `proven` are different words and never stand in for each other.** Code that was written is `done`. A journey somebody walked is `proven`. Collapsing the two is how a feature ships looking finished and unverified at the same time.

Translate honestly from what the agents reported, and never upgrade a status on the way up: a sign-off whose end state was walked is `proven`; a deferred check is `not proven` however clean the rest of the run was; a verification recorded `blocked` is `not proven` and one recorded `fail` is `failed`; a parked gate is `needs you`.

**Which block a row goes in — one test.** *Does this need a decision or an action from you now?* **Yes → Open**, and the row names the exact command — plus its roadmap id when it has one. **No → Emerged**, and the row names the store holding it.

**Filing is orthogonal to urgency, and this is the trap.** Everything fileable still gets filed, so nothing is lost either way — but an item can be both filed and the most urgent thing in the repo (a dry run that bills real money is on the roadmap *and* is what you should do next). Sorting by "will something raise it again?" sends that row to Emerged, where it reads as handled; sorting by "does it need you?" puts it in Open with its command and its id. **An item never appears in both blocks.** Open is your inbox; Emerged is the receipt.

**Open empty still means the session is disposable** — now because nothing needs you, and everything else names a reader that will raise it. That is the question this report exists to answer, so nothing that needs no action from you may sit in Open and make it look otherwise.

**4. Open** — what needs you:

| Item | Why it is open | Next |
|---|---|---|

**Three columns, always.** `Why it is open` ends with the run's recommendation — `recommend: <x>` — whenever the row needs a decision: the options in a clause, then the one the run would take, so overturning it is one word. A row that names a decision and offers nothing is how a gate sits for weeks. Compressing to two is a contract violation, and the column that must never be the one dropped is `Next` — a report that names no command cannot be acted on, which is the whole point of the block. **`Next` is a runnable command**, not a bare roadmap id and not a description: `/fix <id>` is a `Next`; `hosting-emulator-does-not-check-the-artifact-it-serves-is-complete` is not — and neither is a bare `/fix` or `/code`, which needs its goal: carry the row's one-line fix or the item's id as the argument, so the line runs as printed and a standing mission reads the same text as its task. A row whose work belongs to a sibling checkout prefixes the command with where it runs — `in <repo>: /pilot --items <id>` — because the same text typed in this session would run against the wrong roadmap.

One row each for: a parked gate, a gate decided on a **timeout** (labelled as auto-decided, never as their choice), a verification recorded `fail` that **nothing already tracks** (`open-deferrals` excludes a bare fail by design — but if a roadmap item covers it, `/roadmap` raises it and the row belongs in Emerged instead), a task recorded `UAT-only` that nobody has verified, work left in the tree, an unreached task. `Next` is the exact thing to run or click. **Order: the parked gate first, then `failed`, then the rest** — the `Next:` line below is the top row. Nothing open → write `None`.

**5. Emerged** — work that appeared during the run that **nobody asked for**, and that now lives somewhere with a reader. **Both halves are required.** This task's own outputs are not emergent however durably they are stored: a verification it captured and passed, the roadmap item it was addressing flipped to `done`, the log entry it wrote — those are Status rows or nothing. If the run produced no unasked-for work, the honest answer is `None`; a block filled with the task's own artifacts reads as though scope appeared when none did. Every row names its home; there are only three:

| Item | Home | Recommendation |
|---|---|---|

- a roadmap `**Id:**` → `/roadmap`
- a `custom-tests.yaml` entry **this run** recorded `blocked` → Step 0 of `/code`, `/fix`, `/pilot` (name the route: walked after a prod deploy, or open on a named trigger)
- the git tree or a named stash → Step 0 entry hygiene and `/tidy`

**Ranked, each with a recommendation.** Ten filings in a day read as ten equal rows unless the report says which two matter. `Item` carries the priority for a roadmap row — `<id> · high|medium|low`, the `**Priority:**` line the filing sets, which is also what `.claude/skills/roadmap/SKILL.md § Rank` reads — and rows are ordered by that rank rule. `Recommendation` is one of a closed set, and the reader is always given one: `queue` (filed at that priority — the priority *is* the recommendation), `fold into <id>` (a duplicate of an item that already exists — file nothing, name it), `hold until <trigger>` (a verification this run recorded `blocked`), `keep` or `discard — <why>` (the tree or a stash). `act now` is not in the set: that row is Open. Low rows may share one line — `3 low · queue: <id>, <id>, <id>` — never dropped, so the block stays a screen and still names every id.

**No home → the row is Open.** And **needs you now → the row is Open even when it has a home** — filing it does not discharge it, and the id rides in that Open row's `Next` instead. Filing is for **scope** only — work someone would pick up later. Append it to `docs/roadmap.md` in the format `<PREFIX>-dev` step 1.5 defines (`**Id:**`, `**Added:**`, matching the convention the file already uses); the path is `EXEMPT` in PATH_MAP, so no skill load is needed. A parked gate, a timeout decision and a `fail` are **not** scope: they are this run's unfinished business and stay Open. Otherwise this block becomes a way to make Open look empty. Nothing emerged → write `None`.

**Only what this run produced.** The roadmap is not reported here, and neither is a deferral that was already open when the run started — Step 0 listed those, and repeating them at the end is the backlog dump this block exists to prevent. If a row would carry the words "pre-existing" or "not from this run", it does not belong in the report at all: something already raises it, which is exactly why Step 0 showed it to you. **`/whats-up` is the single exception**, and it says so where it inverts this: it has no run of its own, so the standing backlog *is* its subject — reported as counts naming their readers, which is the form this rule was protecting.

**The last line.** After the five blocks, **always** print one `Next:` line — even when the run ended `complete` or `held` and nothing is urgent. A report that trails off in prose ("start a fresh session") with no `Next:` is the omission this rule closes: the reader is left to work out the command, and a filed defect ends unrun. It is **derived from the rows above**, never authored separately, so it can never disagree with them. First gather **the batch: every created roadmap id the report names — Open rows carrying one *and* Emerged rows filed `queue` — into one ranked set** (`.claude/skills/roadmap/SKILL.md § Rank`), cross-repo ids kept in `<repo>:<id>` form. That set is what the `Next` groups, so one `/pilot` picks up this run's unfinished business and what it filed **together**, and the reader is never the batching mechanism. A row with **no** created roadmap id — a cross-repo signal, a parked gate, a bare fact — is not in the batch and is placed by the rules below. A row is **actionable** when something can be done about it now: a command would do it, or it needs a decision **and this run stated which one it would take**. Then:

| The rows | The line |
|---|---|
| a parked gate this session created, awaiting an answer **now** | `Next: resume here — <what it awaits>` — outranks everything (the only case this session must survive); append ` · filed: /pilot --items <batch ids>` when the batch is non-empty |
| the batch has **≥1 id** | `Next: /pilot --items <id>,<id>,…` — the whole batch (Open + Emerged ids), ranked, cited not restated |
| **empty batch**, two or more actionable Open rows, all parked gates | `Next: /pilot --gates` — the gate names are permanent handles, exactly as ids are, and that mission re-measures each one before proposing anything |
| **empty batch**, two or more actionable Open rows, any not a gate | `Next: /pilot <goal naming the set>` — the goal form carries rows `--items` cannot (a signal, a decision), e.g. `/pilot deliver the cross-repo signal and resolve the parked gate in Open` |
| **empty batch**, one actionable Open row | that row's own `Next` |
| **empty batch**, nothing actionable | `Next: none — nothing open, safe to start a fresh session.` |

**A milestone leads the line.** When `graph.py roadmap-open` reports an open item carrying a `milestone`, the line names the lowest one — `/pilot --items <its umbrella id>`, with this run's Open ids under it riding along — in place of the batch rows above. Two things still come first: a `resume here` row, and a `critical` filing. A filing that is not under the milestone is an Emerged row marked `parked`, named in the report and left out of the line. When none of this run's ids is under it, the line says so: `Next: /pilot --items <umbrella-id> — the milestone; this run's filings are parked`. A milestone umbrella with no open children is a later phase nobody has planned yet → `Next: /blueprint <id>`, and its `**Needs from you:**` values are the first Open row, asked until they arrive. **Every open child of the milestone is `blocked — decision missing`** (a value only the user holds) → the line is not a command that would only block again: the first Open row lists those values, and `Next: answer the values in Open, then /pilot --items <umbrella-id>`. No milestone in the roadmap → the table above, unchanged. Measured: six of one user's commands over two weeks were this line copied word for word, every one named the last run's filings, and the next phase the user asked for on day one was never on it.

**Emerged ids ride in the batch, not a suffix.** The roadmap items this run filed with `queue` are part of the `/pilot --items` batch above, so they are named in the main line — a report that files an exploitable flaw now ends on the command that runs it, not a trailing ` · filed:` the reader has to notice. The one exception is the `resume here` row: a parked gate must be answered before anything else runs, so there the filed ids cannot be the `Next` and ride as the ` · filed:` suffix that row names. A `fold into`/`hold until`/`keep`/`discard` row carries no id and adds nothing. Only this run's filings and this run's Open ids, never the standing backlog — that is `/roadmap`'s — except the milestone, which leads the line as stated above.

**A batch is always one command, never one row of many.** `/pilot --items` takes permanent ids and would drop an id-less row silently, which is why a mixed no-id set falls to the **goal form** — it names the whole set rather than leaving the reader to re-derive the rest a row at a time. A report that knows about seven open things and offers one of them has made the reader the batching mechanism.

**A batch may include decisions, and this is what `/pilot`'s single up-front gate is for.** Its Confirm question *is* the plan of record, so a run that recommended a disposition per row hands the user one sitting to accept or override them all through the automatic "Other" — the mistake is offering five gates one at a time when answering five is one decision session. A decision the run could **not** recommend still stays out of the count: proposing a mission around a question nobody has answered would park it on the first task.

**What the `resume here` row means.** It is a gate awaiting an answer *right now*, not a gate the log records as parked — a logged-parked gate is an ordinary Open row, carries its id, and goes into the batch like any other. On the 2nd+ pipeline run of a session, append `— in a fresh session` to the `resume here` line; long sessions degrade quality and it does not need a paragraph.

### How to write it

- Name the thing, then its state. Cut any sentence that would be true of any run.
- No hedging. "mostly", "should be", "appears to", "successfully" all hide the status the table exists to show.
- A `proven` or `failed` row carries its evidence in the row — the command, the url, the screenshot path. A screenshot is a path, not a description of what it shows.
- **A caveat on a status goes in that row's evidence cell**, including what was walked and by which path when the real entry point could not be reached. Written after the blocks instead, it becomes the trailing summary this shape exists to remove — and it separates the qualification from the status it qualifies, which is how a row reads `proven` while the paragraph underneath explains that the actual entry point was never exercised.
- Do not explain what each agent did. That is the delivery log's job.
- Too long? Fold the rows in a good state into one (`N done · M proven`) and keep every other row as it is. **Open is never folded; Emerged folds only its low rows, into one line that still names every id.** If the report does not fit a screen, rows are being written as paragraphs.
- **Nothing after the blocks, and nothing between them.** Every sentence that wants to follow the closing line passes one test: it changes what the reader would *do* → an Open row, with the run's recommendation as the last clause of `Why it is open`; it changes what they *believe* → a Learned bullet, inside the cap of three; neither → cut. "Two things worth knowing", "one judgment call you may want to overturn" are this rule broken by name — a judgment call the run made is an Open row recommending it stand, so the reader overturns it in one word instead of reading a paragraph about it.
- The Verdict states the **state**; the closing line states the **action**. Never let both say "needs you" — Verdict keeps the outcome word and the ship state, and the command lives only in the closing line.

**This run's rows.** Ship state belongs in the Verdict line: "deployed to prod" only after `<PREFIX>-deploy` confirmed CI completion and the health check; "held at UAT per your Ship answer — `--prod` when ready"; or, when a gate is parked, exactly what it is waiting for.

Rows this command produces that the test above places for you:

- **A serve-env started at Step 1.7** — a **Status** row, `done`, stating the **observed end state**: stopped with its port confirmed free, or still running with its url because you asked to keep it. Neither is forward work — Step 1.7 starts it again when the next run needs it. Report what you see, not what this step says should have happened.
- **Paid test usage** — when `PAID_USAGE_CMD` is declared, a **Status** row `paid: <used>/<cap> today` from `bash .claude/hooks/paid-meter.sh --read`; `unmetered` is a Status row too, naming `/dev-workflow:upgrade` as the fix. It is the bill the run cannot show any other way.
- **Parallel children qa dispatched** — its handoff `Fanned out:` count — is a **Status** row, `done`, with what they covered as the evidence. Nothing is owed; it is reported because it is a real cost the run has no other way of showing. Any priors carried rather than re-walked ride on the same row as qa's `Tests:` line reports them.
- **A value the pipeline resolved** — the regression scope when Step 0.5 carried `auto` — is a **Status** row carrying the reason from qa's `Tests:` line. Use the `Decisions:` provenance to place these: `agent` and `pilot-auto` are Status, **`timeout` is Open**, because that is the only case where the user was asked and did not answer.
- **A `prod-walk:` carried out of Step 2 that Step 4 never ran** (the run held at UAT) is an **Emerged** row: it stays filed as `last: blocked`, and the row names what discharges it — `/code --prod`. It must never vanish just because the deploy step was skipped.
- **A task recorded `UAT-only`** at Step 0.5 captured nothing and persisted nothing, by the user's own instruction. Its acceptance row in Status is `not proven`, and it is an **Open** row: `Next: verify live — <the acceptance statement>`.
- **Scope `<PREFIX>-dev` appended** — the ids on its handoff `Roadmap:` field — is an **Emerged** row, one per id. Scope this command uncovered at the top level and nobody filed is **Open** with its command, unless you file it here per block 4.
```

---

## § /pilot — references/start.md

Step 0. Read at the start of every run, before any task.

```markdown
# Start

## Step 0 — Flags + entry hygiene

**Flag parse (first):** `--unattended` → nobody is present: the ids or goal typed are the Confirm, Ship = hold, Budget = None unless `--grant` says otherwise, `[large]` items skipped, planned questions = 0 — the standing mission (no goal, no store flag) implies it; `--agents <session|opus|sonnet|…>` → pass that model on every subagent dispatch of this run, dev, qa, pm and verify (default: none passed, each agent file's Sonnet applies, `Complexity: hard` items lift dev and qa to the session model); `--budget <pts>` → the most the workflow's runs may spend of the **current 7-day window**, in the points `usage-snapshot.sh --read` prints (default **30**; the ledger in `last-run.json` carries what earlier runs in the same window already spent); `--max-tasks N` → cap the task list at N (default 10 on the standing mission, none on a goal or `--items`); `--items <id>[,<id>…]` → the task list is these roadmap `**Id:**` values, in this order (see Decompose); `--gates [<name>[,<name>…]]` → the task list is parked verdicts (see Decompose); with no names, every one `open-gates` returns; `--deferrals [<name>[,<name>…]]` → the task list is blocked or deferred verifications (see Decompose); with no names, every one `open-deferrals` returns; `--prod` → `ship_mode = prod`; `--no-push` → `ship_mode = hold` and `no_push = true`; `--grant <unit>=<N>` (repeatable) → seed the resource ledger below; `--regression full|auto` → the mission's test scope, otherwise `smart`. **`--regression full` on a mission is refused unless the Confirm answer carried its price** — it re-covers every prior per task *and* per fix cycle, measured 8–17× a `smart` mission of the same size, and a `smart` 10-task mission already cost 714M tokens; `auto` on a mission resolves per task to `smart` and can never reach `full`. Strip all flags from the goal used below. **No goal and no store flag → the standing mission** (see Decompose): `ship_mode = hold`, and the gate is not asked. Otherwise, if neither ship flag is present, `ship_mode` is decided by the Ship question in Step 1.

**One run at a time.** If `.claude/pilot/running` exists and is under 6 h old, another `/pilot` — a loop iteration, a Desktop scheduled task, a check-in in a second session — is active in this repo: report "a run is active since <its timestamp>" and stop, because two missions committing into one tree is a collision nothing below can untangle. A marker older than 6 h is a killed run: say so, remove it, continue. **So is a marker older than `.claude/pilot/limit-hit` from the same session** (the `limit-mark.sh` hook writes that file — timestamp, session id, `error_type` — on the turn a limit refuses, which no agent can report): that run died on the allowance; treat it as your own unfinished run below rather than waiting six hours for the marker to age out, and quote the `error_type` line in the entry report, since whether a claude.ai usage limit arrives as `rate_limit` is a fact the docs leave open and this file settles. **A marker that is your own is a resume, never a decline**: if this session dispatched the run the marker belongs to and never reached Step 3 `(d)` — a subagent died on a usage limit, a loop firing landed mid-task — then this firing continues that mission: apply the salvage protocol to whatever never returned a handoff, finish the task in flight, close out, and only then take new work. Declining your own run is how a fixed-interval loop stalls for six hours after a limit reset while the marker ages out. Otherwise write it now — two lines, the timestamp and **this session's id**: `mkdir -p .claude/pilot && printf '%s\n%s\n' "$(date -u +%FT%TZ)" "$CLAUDE_CODE_SESSION_ID" > .claude/pilot/running` — and let Step 3 `(d)` remove it; the `pilot-cleanup.sh` hook removes it on session end too, but only when the second line is its own session, because two sessions in one repo are normal and a blind removal would unmark another mission. In the same command write the run's record skeleton, so every per-task figure Step 2 records lands in **this** run's file rather than the previous run's: `.claude/pilot/last-run.json` = `{"ts": "<now>", "session_id": "$CLAUDE_CODE_SESSION_ID", "mode": "standing|flagged|goal", "unattended": true|false, "verdict": "running", "per_task_cost": {}, "window": {"seven_day_resets_at": <epoch|null>, "spent_pts": <N>, "budget_pts": <N>}}` — `(d)` finalises the rest. **The window ledger carries across runs:** read the previous `last-run.json` first; when its `window.seven_day_resets_at` equals the `resets_at=<epoch>` the 7-day line of `usage-snapshot.sh --read` prints now, copy its `spent_pts` into the skeleton, otherwise start at 0 — the epoch is the join key, never the formatted time, and a line marked `borrowed` still carries the account's epoch (the window is per account), so `borrowed` is a reading, never `unknown`. `budget_pts` is `--budget` or 30. **Then check `.claude/pilot/stop`:** if it exists, report its first line (who wrote it and why), delete it, and stop before any task — a stop file is honoured once and removed by the run that honours it, so it can never stop every future run. Measured before this: an install's `ts` read 16 hours older than the file's own mtime, because Step 2 had been writing into the last finished run's record. The directory is gitignored and `EXEMPT` in `governed-paths.conf`; nothing in it is mission state.

**Entry hygiene:** run `git status --porcelain` and `git rev-list --count @{upstream}..HEAD` (report "no upstream" rather than failing when the branch has none). If the count is non-zero, say so in one line with the reason if you can see it — held commits are work that already passed review and is waiting on a decision, and **nothing else raises them**: a close-out's Open row dies with its session, and entry hygiene is the only step that runs before every task. Report, do not gate; if the held set overlaps the paths this task will touch, say that too, because the task is about to build on unshipped work. **Say it first when a held commit is live**: a `docs/project-log.md` entry whose hash is in that held set and whose `**Deployed:**` line names a prod env means production runs code the remote does not have, so the next deploy from the pushed branch silently reverts it — the line names the push that closes the gap. Measured: a prod Lambda ran ~100 held commits through a cross-repo cutover, and both sessions had to remember by hand not to redeploy over it. If tracked files are already dirty, stash the pre-existing WIP **now** with a named stash (`git stash push -m "preexisting-wip"`), tell the user, and restore it at close-out. If the WIP overlaps paths this mission will touch, do not stash it blind — tell the user and run `/tidy` scoped to the overlapping paths first, then resume here.

**Open deferrals and gates:** run the same read `.claude/skills/code/SKILL.md § Step 0` defines — `python3 .claude/graph/graph.py open-deferrals` — plus `python3 .claude/graph/graph.py open-gates`, and report each as a line, with the same silent skip when the script is absent or exits non-zero. On the standing mission these two reads are part of the `/whats-up` read Decompose runs — run that once there and report its Status rows here, rather than reading the same stores twice. A mission is the main way work starts, so leaving it out would mean nothing raises a deferral for the whole run. Report only: the routine list does **not** go into the Step 1 gate, which already carries a task per line. Report a gate with the condition and age `open-gates` returns, and name `/pilot --gates` as what settles them — a gate waiting on a trigger that has not fired is not a decision anyone can make today, and reporting it as one is why they accumulate. The one exception is that command's escalation — the same *fixable* blocker named by 3+ open deferrals, or a single verification deferred 3+ times: add it as a line in the Confirm question, so the user can redirect the mission to the blocker through the automatic "Other" rather than spending the run on top of it.

**Cross-repo** — when an item names a `<repo>:<id>`, when this mission is a step of an umbrella's cutover order, or when it was started by a cross-session message, read `.claude/skills/pilot/references/signal.md` now: the two orders, the step's Step 0 probe, and what a received message may run.

**Allowance:** run `bash ~/.claude/usage-snapshot.sh --read` and report its lines verbatim. That script owns every arithmetic rule — which sessions to believe, how to reconcile them, when a figure is dead — so **never read the snapshot files directly and never recompute a figure it prints**. The aggregation is not optional detail: one machine ran 12 concurrent sessions and a shared file flipped between 46% and 7% for the same window four seconds apart; a run that reads raw files will read one of those. `unknown` on any line, or no such script (a cloud session has none; read it as `unknown` everywhere) → say so and **proceed** — a mission that halts because a status-line script did not run halts for no reason, and a fresh session has no figures until its first API response. Report only; the decision is Step 2's. Nothing here gates.

**Paid usage:** run `bash .claude/hooks/paid-meter.sh --read --fresh` and report its first line with the usage beside `PAID_DAILY_CAP` from `.claude/hooks/governed-paths.conf` — `paid: <used>/<cap> today`; `unmetered` → the row `paid usage: unmetered — /dev-workflow:upgrade to declare`, because paid tests then run with nothing counting them; `unreadable` → the row `paid usage: unreadable — paid tests stay closed until it reads`; `none` → no row. On an unattended run also follow `<PREFIX>-deploy § Budget check` and report its one line. Report only — `paid-meter.sh` is the gate.

**And say how this run keeps going**, in the same line. Inside this session it needs nothing from anyone: the `pilot-continue.sh` Stop hook continues any turn that ends while this session's run is open and nothing is in flight to wake it, and a 5-hour stop schedules one wake-up at the reset (Step 2). That is the whole mechanism — no recurring job, no new session. What no hook outlasts is a limit that lands **inside** a task: a background agent dies, and the turn that reports its death is not one Claude Code's auto-continue resumes (measured twice: 2h19m and 2h53m idle after the allowance had returned, once with `autoContinueAtUsageLimit` on). Step 2 stops between tasks so that stays rare; when it happens anyway, `limit-mark.sh` records it and the next `/pilot` resumes the run under Step 0's own-marker clause.

**Keep the machine awake for the run.** On macOS (`uname` prints `Darwin`), start `pgrep -f "caffeinate -i -w $PPID" >/dev/null || (nohup caffeinate -i -w "$PPID" >/dev/null 2>&1 &)` — `$PPID` of a Bash call is the Claude Code process, so the hold ends when the session does and a loop firing never stacks a second one. Elsewhere, say in the entry report that nothing holds the machine awake. Measured: about 40 hours of agents stuck inside one deploy or one Bash call that takes minutes awake — 21 h, 11 h and 7 h — on machines that slept mid-run. It does not hold a closed lid on battery; say so when the run is started from a laptop.
```

---

## § /pilot — references/plan.md

Step 1. Read once per run, to build the task list and ask (or skip) the gate.

```markdown
# Plan

## Step 1 — Mission plan + single gate

**Scope first.** When the tasks come from a goal or `--items`, read `.claude/skills/pilot/references/scope.md` now: it routes every item the goal covers, so none is only listed. The standing mission, `--gates` and `--deferrals` skip it.

**Decompose.** Build the task list from whichever source applies:
- **Pre-selected items** (`--items <id>[,<id>…]`, how `/roadmap` hands over a set): the ids **are** the selection, already ranked — take them in the given order and read each item's body in `docs/roadmap.md` for its description. **An item with no `**Complexity:**` line is tagged here, once** — first by path, then by judgement: if the paths the item names or its body plainly touches intersect `UNATTENDED_DENY` in `governed-paths.conf` (deploy mechanism, auth, and whatever the project added), it is `hard` with no judgement asked, because that is the one criterion a grep can answer and the one a judgement call under-tagged on a real run (a consent-after-sign-out fix ran on Sonnet as `routine` while syncing the auth pattern); otherwise `routine` or `hard` from that body and the criteria `/blueprint` states — and the line is written into the item (one bookkeeping commit, `roadmap: complexity on <ids>`), so the judgement is made where the body is in front of the model and the tag then decides the task's dev and qa model; it is never re-derived on a later run, and nothing else about the item is touched. Skip selection and ranking only; everything below still applies to each item, including the per-task derivation and the split rule. An id that matches no roadmap item is reported at the gate and dropped — never silently guessed at; an id whose item is no longer open (`done`, or closed by a later entry) is skipped and reported the same way, which is what lets a fixed-interval loop over `--items` take one id per firing and run out rather than repeat the first. **An id other items name as their `**Parent:**` is an umbrella** (what `/blueprint` writes): it expands in place to its open children in `**Depends on:**` order and is never run itself — its body is the plan's context and decisions. A child whose `**Depends on:**` names a sibling that failed in this run is skipped and reported, never started on top of it. An umbrella in a sibling checkout — `--items <repo>:<id>` — expands the same way, to the open children **here** whose `**Parent:**` names it; a child `roadmap-open` returns with `waiting_on` is not started but stated `waiting` on that `<repo>:<id>`, per `references/signal.md`. **And what those items reveal is part of the mission:** everything the run files while it works — `follow-up` and `pre-existing` alike, and what it files from qa's findings — is sorted as it arrives (Step 2 (c)): what serves the run joins the task list, the rest is parked and reported, because a run left overnight that ends on a list of filed items has handed its work to the next run. Nothing else from the backlog is taken: starting new work is the standing mission's job, and the reason a bare `/pilot` exists. **The same holds for verifications this run's own tasks left `blocked`** — the checks a task **captured or half-walked**, never a prior that qa recorded `blocked — not reached` under the regression stage's call budget (those are the cap doing its job and belong to `/pilot --deferrals`; a real run asked, correctly, whether 48 unreached priors on a hub file counted, and they do not): when qa's handoff carries such a check on the task's paths whose `reason` a non-prod env with a `url:` can answer and no metered unit prices, append one re-walk task for it (the deferrals lane's shape, `custom-tests.md` owns the walk); a check that needs an out-of-band trigger, a prod-only env, or a paid run stays carried with its route named, exactly as the deferral routing says — a mission starts no paid generations to prove its own checks.

  **The decisions block follows the child, not the address.** Any task whose item carries a `**Parent:**` reads that parent once (`graph.py item <repo>:<id>` when it lives in a sibling checkout) and pastes its `**Decisions made here so the executor does not:**` block into the dev prompt under `Plan decisions:` — whether the mission was given the umbrella, the child list, or one child by name. A subagent then reads it from the cached prefix instead of re-deriving a choice the planner already made, and the plan's own executor rule (deviate-and-record when attended, `blocked — decision <n> contradicted` when not) travels with it. Keying the paste to the umbrella address instead left one child of eight dispatched with no decisions at all on a real mission, because the plan's `**Run:**` line named the children.
- **A store of open claims** (`--gates` today): the flag names a store, the store's query returns the claims, and each returned claim is one task. Nothing else about the mission changes. A **claim** is a record plus the condition that would resolve it — a parked verdict, and later a deferral or a stalled item; they decay the same way, so they decompose the same way and this bullet takes each new store as another row, never as a second mechanism.

  | Flag | Store | Query | Fallback when the query cannot run |
  |---|---|---|---|
  | `--gates [<name>…]` | the delivery log | `python3 .claude/graph/graph.py open-gates` | `grep -n '=parked' docs/project-log.md`, reconciled by hand exactly as `.claude/skills/whats-up/SKILL.md § Step 2` describes |
  | `--deferrals [<name>…]` | `custom-tests.yaml` and the delivery log | `python3 .claude/graph/graph.py open-deferrals` | none that fits a context — report `graph unavailable` and stop; a deferral's condition is its `last.reason` |
  | *(no goal, no flag)* — the **standing mission** | every store `/whats-up` reads | `.claude/skills/whats-up/SKILL.md § Step 1–2` — the read and the reconcile, run once, exactly as that command runs them; its `Open` rows and `Emerged` counts are the claims | that command's own table names a fallback per store |

  Each task **re-measures the claim's condition and states one verdict from the ladder in Step 2** — that is its acceptance statement. A `--deferrals` task's condition is the verification's `last.reason`, and its verdict is the verification's outcome: it re-walks the check exactly as `<PREFIX>-test` would and records `last:` through `run-checks.py record`; `pass` closes it, `blocked` restates the trigger, and a `fail` is a pipeline task on the next run, not this one's problem to fix. A check the re-measure finds **cannot be walked by anyone** — its baseline code is gone, its subject removed, a newer check owns the assertion — is the ladder's `superseded` / `expired` / `moot`: the run records it `retired` with the measurement that decided it as the `reason`, `(pilot-auto)`, and it closes. Never `pass` for a walk that did not happen, never left `blocked` to be re-raised by every later run, never deleted from `custom-tests.yaml` — the log entry that deferred it still names it. A check that *could* be walked but costs money or a person is not moot; it stays `blocked` and its cost is the trigger.

  **The standing mission's tasks are `/whats-up`'s rows, filtered to what a run can do.** A critical in `watch.py open` comes first: the upgrade item `/audit` filed for it, else an `/audit` task, ahead of every other row — unless a person set that item `parked` or `blocked`, which keeps it in the count but off the front — an advisory is published against code prod already runs, so nothing else on the list is more urgent. Take its `Open` rows in their order and keep each one whose `Next` this run could execute, mapped onto the shapes above rather than onto anything new: a parked gate becomes a claim task exactly as `--gates` shapes it; a recorded `fail` or a closable `blocked` becomes a pipeline task whose acceptance statement is the verification's own `assert`; a deferral whose recorded trigger has since fired becomes a re-walk task as `--deferrals` shapes it; an in-progress roadmap item becomes an item task as `--items` shapes it. Then append the `Emerged` roadmap backlog ranked per `.claude/skills/roadmap/SKILL.md § Rank` as further item tasks, up to `max_tasks` — features included; the roadmap's own `**Priority:**` and `**Status:**` are the only ordering, and a person changes what a run picks by changing those, never by editing this command. A row only a person can act on — `verify live`, a `resume here`, a decision with nothing left to re-measure — is carried to the mission report untouched: never turned into a task, never dropped. The task is read-only, so it needs no serve-env and no QA cycle; route it to the lane that owns whatever the condition measures, else the lane named in the claim's own log entry, else `pipeline`, and let it exit at that lane's declared `close-out`. **Claims whose refreshed evidence is the same set are one task, and that task answers every one of their names verbatim** — one repair is routinely parked under two names, and one lane routinely parks the same name once per run; answering only the name you happened to read leaves the others parked forever. A named claim the query does not return is reported at the gate and dropped, never guessed at.
- **Roadmap-shaped goal** (the goal names the roadmap or matches its items): read `docs/roadmap.md`, select the open items the goal covers, and rank them per `.claude/skills/roadmap/SKILL.md § Rank` — one rank rule, stated once, so the order a user saw in `/roadmap` is the order a mission runs.
- **Target-state goal** ("improve X until Y"): derive 2–3 **success criteria** — measurable checks, each with a command or observable that decides pass/fail — then derive the initial tasks that most plausibly move toward them. The loop re-plans between tasks; the criteria, not the initial list, define done.
- **Plain batch** (an explicit list of things to do): one task per item.

Cap at `max_tasks` where one applies (`scope.md` 6). For each task derive: a one-line description, an **acceptance statement** (the end state in the user's terms — where the journey lands, not what changes), 1–3 verifications derived *from that statement* (`{assert, type}` — UX / Integration / E2E, same vocabulary and same mandatory end-state rule as `/code` Step 0.5), and a **lane**. The end-state check matters more here than anywhere: this lane runs unattended, so a task that ships a half-journey has no one present to notice it dead-ends.

**Lanes, `apply:`, `reversal:`** — before routing any task to a lane other than pipeline or tweak, and whenever `--gates` is set, read `.claude/skills/pilot/references/lanes.md`: the discovered lane registry and what a lane owes.

**Split broad tasks (do this before the gate).** A single item that applies **one uniform change across an enumerable set** — phrased with "~N", "each", "all/every X", plural targets, "across the <collection>" — is really N sub-tasks. Bundled into one pipeline task it balloons the dev agent past a healthy context window and hands QA an unreviewable diff (the observed failure: one "invert ~9 modules" item ran 49 turns / 222k context / 41 min and had to spawn its own sub-agents to cope). For each such task, enumerate the concrete target set, then:
- **Split into bounded chunks** — group the set so each chunk is one coherent review unit (rule of thumb: ≤~5 files of the same uniform change per chunk), one `pipeline` task per chunk, sharing the parent's verifications. This is the **default** — a bounded pipeline unit keeps context healthy and the per-task diff reviewable.
- **Cap tension:** if splitting would exceed a `--max-tasks` cap, don't silently drop chunks — keep the item **whole** but tag it `[large]` in the gate list with the target count, so the user sees the ballooning risk and can raise `--max-tasks` or pre-split via "Other". Never split a task whose changes are genuinely interdependent (a single edit touching N files together) — that's one review unit, not a set; tag it `[large]` instead. **An unattended run does not run a `[large]` item at all**: with nobody to raise the cap or pre-split, it becomes an Open row in the report with `Next: /pilot --items <id> --max-tasks <N>`, because a 49-turn dev nobody watches is the failure this rule exists to prevent.

**Gate.** Ask everything in **one AskUserQuestion call** — the only planned interaction of the run, and the last: nothing after it asks, except an irreversible gate that parks on silence and, on a `--gates` mission, the disposition table at `(a0)`. The scorecard's `Questions` row counts what was actually asked against this:

**Typed ids are the Confirm.** On `--items` the ids a person typed are the scope they chose, so there is nothing left to confirm: ask **neither Confirm nor Ship** — only the decisions `scope.md` found missing. Ship is Hold — prod is still asked, once, by the close-out's irreversible gate, which parks on silence — and the rest of the gate is **Budget alone**, asked only when a task routes to a metered lane no `--grant` covers. Confirm comes back only to carry the price of `--regression full`. With nothing to ask, print the task list as a status line and start the loop. Measured on three projects: the confirm on ids the user had just typed waited 414 and 132 minutes, and twice overnight (8.7 h and 10.7 h), with the same task list it then ran.

1. **Confirm**:
   - question: "Fly this mission? <goal> — <N> tasks: <numbered task list with lanes and verifications, then the items routed `close`, `plan` and `person`, one line each; split chunks shown as sub-items; any `[large]` tag with its target count; success criteria if any; every `waiting` child and every later cutover step this session will run on a signal, each with what it waits for> · Regression: <the mission scope> — <N> tasks x <scope>"
   - header: "Confirm"
   - options:
     - label: "Launch (Recommended)" — description: "Run all tasks unattended; everything holds at UAT until close-out"
     - label: "No, cancel" — description: "Stop here"
   - The automatic "Other" field lets the user reorder, drop, or add tasks and amend verifications or criteria — incorporate, restate the updated plan, and re-ask the full gate once.
   - **A claim's disposition is never stated here.** On a store-targeted mission this question settles *scope* — which claims get re-measured — and nothing else. The only evidence available now is the parked evidence, which is the evidence this lane exists to distrust: a disposition offered from it is a guess the run is about to contradict, and the user who accepts it then gets asked the same question again at `(a0)` and reasonably reads it as a repeat. List each claim with its age and what it currently says would answer it, and say in one clause that the recommendations come after the re-measure. Scope once, dispositions once — never the same decision twice.
2. **Ship** (omit when `--prod` or `--no-push` already decided it, and in a cloud session, where Ship is always Hold: `<PREFIX>-deploy` § Cloud session):
   - question: "Ship after the mission completes clean?"
   - header: "Ship"
   - options:
     - label: "Ship (Recommended)" — description: "If every task signs off clean, deploy/push to prod at close-out without asking again. On projects where push fires prod CI, shipping = prod deploy."
     - label: "Hold at UAT" — description: "End committed but not pushed/deployed; ship later with /code --prod or by asking"

3. **Budget** (include only when a task that can spend the unit routes to a lane whose `spend` is `metered:<unit>` **and** no `--grant` already covered that unit). A task whose item produces only files — a report, copy, a plan — cannot spend it; when no task can, skip this question, dispatch those tasks without a ledger check, and report any spend one reports as an Open row. Measured: a run asked for a paid-post grant for two tasks that each wrote one file:
   - question: "Grant a budget for <unit>? <M> task(s) route to metered lanes."
   - header: "Budget"
   - options: two or three concrete grants sized to the task count (e.g. "20", "50"), plus "None — skip those tasks". The automatic "Other" accepts an exact number.

**Budget, ledger and the price in the question** — read `.claude/skills/pilot/references/allowance.md` before composing the gate: the resource ledger for metered lanes, the regression price in tokens, and the allowance line the question repeats.

**A loop never asks.** On a fixed-interval loop every firing is a fresh invocation of this command, so a gate would be asked every half hour and, with nobody present, would wait until someone returned (measured: a firing asked at 20:15 and started at 23:27). So every loop line carries `--unattended`: the ids typed into the loop *are* the Confirm, given once when the loop was started; Ship is hold; `--grant` on the loop line is the Budget. There is nothing to inherit between firings and nothing to time out. The standing mission is unattended without the flag, which is why `/whats-up`'s `Loop all:` line carries none.

**Standing-mission gate.** A standing mission, or any run with `--unattended`, asks **nothing here**. Every task came from a record the project already keeps — a parked gate, a blocked verification, a roadmap item with its own priority — so there is no scope for a person to confirm, and nobody is assumed present: Ship is Hold, Budget is None unless `--grant` came on the command, regression is `smart`, and the run is **unattended** from its first task. A task that routes to a metered lane whose unit no `--grant` covers is dropped exactly as the ledger says — but with no gate to report the drop at, each such task is an **Open** row in the mission report, `Next: /pilot --grant <unit>=<N>` sized to the cohort the task states, because a drop nobody sees here is a row `/whats-up` re-proposes every day and nothing ever runs. The escalation line that would have gone into Confirm (the same fixable blocker behind 3+ deferrals) becomes an Open row in the report instead, with `Next` naming what would build the blocker. A flagged or goal mission asks exactly as above; `/pilot --gates` at a check-in is the way to be asked everything the standing runs parked, and `/whats-up`'s closing line already names it.
```

---

## § /pilot — references/scope.md

Step 1, before the task list. Read when the tasks come from a goal or from `--items`.

````markdown
# Scope — every item the goal covers gets a route

A goal is finished when nothing it covers is left, not when the ready items are done. So before the task list, every covered item gets exactly one route, and none is only listed. Measured: asked for every high item in two repos, a session sorted 14, offered to run 5, explained why the other 9 were not ready, and stopped; each of the 9 then needed a command from the person.

**1. The covered set.** All items the goal covers, from `graph.py roadmap-open`, or the `--items` ids. A goal that filters ("all high") filters children by their own fields too, and a priority includes every higher one, so `high` takes `critical`. An umbrella the goal names, or that `--items` lists, stands for all its open children; one that only matched the filter is not counted beside them, and is counted itself when it has none. State the number, and from here handle every item as `plan.md`'s **Pre-selected items** says, its `**Complexity:**` tag included. An item is left out only because the goal does not cover it, never because it is hard, large or blocked.

**2. One route each**, the first row that fits:

| Route | When | What the run does |
|---|---|---|
| `close` | the work looks finished (an umbrella: see below) | re-measures the item's own end state, before the question. Seen now by the standard qa uses (a journey walked, a behaviour run; reading the file is enough only when the file is the end state), or a recorded pass that nothing has touched since → `done` with an `**Updated:**` line naming the evidence, `(pilot-auto)`. Not there → the next row that fits, with what is missing. Only visible live, where this run may not look → the item is `person`, that check its step, and it stays open. A commit that mentions the item is not evidence |
| `plan` | it is too big for one task and is not one uniform change (that one splits, per `plan.md`); or several covered items lead to one risky change, which is **one** plan and not several | plans it (4 below), then runs its children |
| `decide` | one choice is missing, and the rest is ready | asks it (3 below) with a recommendation, then runs the item |
| `person` | what is left needs money, a production change, a credential, DNS, a console, or a machine this one is not | one numbered step in the report's first Open row, with what to do and what it unblocks |
| `run` | everything else | a task |

- **An item that is only partly a person's** takes the route of the part the run can build; the rest is a step in the person's list, counted there and not as a second route. A check that needs a paid or production run waits as a `person` step **after** the tasks it would test, so one run tests them all.
- **A capability a person switched off is a decision, whatever the item says.** An item that would turn it back on is `plan` when it needs one and `decide` otherwise; either way the question says who switched it off and why, and silence leaves it off. An umbrella whose stop rule tripped is the same for the children that rule is about; its other children keep their own route.
- **An umbrella with no open child** still marked open is a `decide` question, "close it?": another branch or machine may hold children nobody pushed. Silence leaves it open.
- **Another repo's items**, and an item filed here whose work is there, are counted and handed over, never planned, asked about or worked here (`references/signal.md`): one Open row per repo, `Next: in <repo>: /pilot --items <ids>`, whose own scope routes them. One that only needs closing here is closed here, reading the sibling's code to judge it and changing nothing there.

**3. One sitting.** Every `decide` question, every decision a plan leaves to the user, and the questions `plan.md`'s gate already has go in **one** `AskUserQuestion` call before the first task. Nothing is asked after it. The call holds four questions. Each decision gets its own, its options the real choices with the recommended one first. Too many for the call → a switched-off capability, money and what a plan leaves to the user keep their own, and the rest share one, header `Decide`: a numbered row per decision (the item in plain words · the choice · recommended · why), with the options `Take the recommended values (Recommended)` and `Run only what needs no decision`; "Other" overrides per row. A capability a person switched off is never inside that shared one. Still too many → Ship is left out and is Hold, then the plans' smaller decisions join the shared one. On `--items` this is the only reason to ask beyond Budget. A choice the run can undo and that no person would want to own is never a question: take it and report it, as a task does (`loop.md`).

No answer → `.claude/skills/code/SKILL.md § Gate policy`: a reversible choice takes the recommendation, labelled as it says there. A plan's user-owned decision, a switched-off capability, money and production stay unanswered: those items become Open rows, and **everything else runs**. That includes the rest of a plan: its children that do not rest on the unanswered decision are written and run, the others are left out of the written plan and stay in the saved draft, so nothing defaulted is ever read as decided.

**4. Plans.** Planning comes before the question, so say in one line that it follows. First commit the closed items and the complexity tags (`roadmap: scope — <ids>`), because the planner stops on a roadmap with uncommitted edits. For each plan, dispatch one `general-purpose` agent, in parallel (two plans that touch the same files are one plan), on the model `.claude/skills/blueprint/SKILL.md` names in its frontmatter (the session's when that one is unavailable): "Follow `.claude/skills/blueprint/SKILL.md` Steps 0–5 for `<goal or ids>`. Save the draft as Step 6 says. The covered items keep their ids and become its children: in the open umbrella any of them already has, else in a new one. No cap on children. Do not ask, do not write `docs/roadmap.md`. Return the draft's path, its children with sizes, and each decision that is the user's, with your recommendation and the children that rest on it." One that returns no draft holds up nothing: its items are Open rows with `Next: /blueprint <id>`. An agent and not the skill, because a skill's `model:` stays on for the rest of the turn, which here is the whole run. A covered item the plan absorbs becomes a child or is named in it; it is never also a task.

**5. Write the answers down before the first task**, so a run that dies can be continued from the files: `**Decided:** <value> — user, <date>` on each decided item (`auto-selected on timeout` when it was), each answered plan per blueprint Step 6 **On confirm**, in one commit `roadmap: decisions — <ids>`. A decided item's line goes into its dev prompt under `Plan decisions:`. A later run finds the decision on the item and routes it `run`.

**6. The list has no default cap.** It is every `run` and `decide` item plus every plan's children, in `.claude/skills/roadmap/SKILL.md § Rank` order. Only a `--max-tasks` the person typed shortens it; the budget, the allowance and the stops in `loop.md` still end the run, and the resume row then carries every id left.

**Unattended** (`--unattended`): the same routes, and nothing asked. `run` and `close` proceed; a `decide` item and a `plan` item are Open rows with the recommendation and `Next: /pilot --items <id>`.

**Report.** The scorecard's `Scope` row accounts for all of them: `<N> covered: <a> run · <b> decided · <c> planned · <d> closed · <e> yours · <f> in <repo> · 0 without a route`, plus the number of steps in the person's list. It is written from what happened, not from the plan: a decision nobody answered, and every item resting on it, counts as `yours`. The Verdict is `goal met` only when each covered item is done or closed; with only `person` steps left it says so and points at them.
````

---

## § /pilot — references/loop.md

Step 2. Read when the loop starts, and again after every compaction.

```markdown
# Loop

## Step 2 — The loop

Work the task list in order until: tasks exhausted, or the allowance runs out (below). All success criteria passing, or a `max_tasks` cap reached, ends the **selected** work only — tasks appended for what the run filed and served (c) still run, and do not count against `max_tasks`; the budget and the allowance are what bound them. No user gates inside the loop.

**Stop between tasks, never inside one.** Run `bash ~/.claude/usage-snapshot.sh --read --mark task` before and after each task, and `df -Pk .` beside it, and print `python3 .claude/skills/<PREFIX>-review/scripts/watch.py open --line` after it (start a detached `refresh --if-older --background` first) — a local read, so the boundary never waits on the network. The rise in `% used` across a task is what the whole account spent meanwhile — this run and every other session — and the allowance runs out at that rate, so it is what the wall stop compares. Before dispatching the next task, do this arithmetic **per window** and write the numbers in the progress line:

> `left` is what the read prints. `cost` is the rise across the task just finished. **Start the next task only while `left > cost`.**

Worked, from a real run: 7-day printed `91% used, 9% left` and the task that had just finished cost 3 points. `9 > 3`, so the mission continues — with two more tasks of headroom. **A percentage is not a threshold.** 91% "feels" empty and a run stopped there on that feeling, three tasks early; the rule is the comparison and nothing else. Conversely 60% used with a task that costs 40 is a stop.

| Condition | What the run does |
|---|---|
| `five_hour.left ≤ cost` | **Pause the mission here, without closing out** — the marker, the held commits and the gate answers stay with this session. Refresh the handover (the context ladder below), then schedule **one wake-up at the reset**: `CronCreate` with `recurring: false`, pinned to the 5-hour line's `resets_at` plus 3 minutes, local time, prompt `Resume this session's paused /pilot run (<its arguments>): read .claude/skills/pilot/references/loop.md, read the allowance, apply its stop rules, then continue the task list from the next task.` State the reset time and the wake-up time, then end the turn — `pilot-continue.sh` lets it end because a wake-up is scheduled. One wake-up per pause, never a recurring job: the session already holds the mission and needs one prompt after the reset. Measured: a run paused at 10:55 with 12 points left resumed itself at 11:57 this way. If the wake-up cannot be set — no cron tool in this session, or the 5-hour line has no `resets_at` — close out per Step 3 instead and make the closing line `/pilot --items <the ids still open, filed ones included> --no-push`, so the run is never left open with nothing to resume it |
| `seven_day.left ≤ cost` | **Stop and say when it returns.** Close out per Step 3; no wake-up, because one waiting for days is a worse answer than a sentence |
| Either window `unknown`, or the measured cost ≤ 0 | That window decides nothing **for the task in front of the run** — carry on. Unknown is never read as empty, and a window that moved less than its own resolution says nothing. But an `unknown` 7-day figure **turns continuation off**: a loop or scheduled firing reports the unknown and exits without starting work, and a mission takes at most 3 tasks — a run that wants to keep going must be able to see the wall. **In a cloud session the 3-task limit does not apply:** the figure is always `unknown` there and every finished task is already pushed, so a refusal at the wall costs one task. A mission a person started runs to the end of its list plus the follow-ups (c) serves; a loop or scheduled firing still exits |

**A reading that contradicts an earlier one is discarded, not obeyed — and never voids the signal.** Within one window `% used` can only rise; a drop means the reader saw a stale session, which the script's own aggregation should already have removed. If a printed figure is *lower* than one this run printed earlier for the same window, keep the earlier figure, say in one line that the reading was discarded, and go on using the higher number. The cost of getting this backwards is measured: a mission read 5-hour at 75%, decided correctly to stop, then took a contradicting read one minute later, **reversed its own decision**, ran into the wall, and had a subagent killed mid-write against production Firestore. Abandoning the signal on a contradiction is how a correct stop gets undone.

**The weekly budget is the ceiling across runs, and it is checked before every task.** It counts only what this run spent, never what other sessions spent beside it: a task's **own cost** is the 7-day rise times the `share:` line of the after-task read (this session's spend over all sessions' spend since the before-task read), or the whole rise when the share is `unknown` — an upper bound. Measured: with 12 sessions on one account, a run forecast 15 points for a task when its earlier tasks had cost 0–3, because it charged the task the whole account's rise. `spent_pts` in the window ledger plus a **forecast** of the next task must stay under `budget_pts`: the forecast is the own cost of the task just finished, else the median per-task cost in the previous run's record, else 1 point — never 0, because a forecast of 0 is a 29-point run that never stops. Over the ceiling → close out here, say `budget spent: <spent>/<budget> pts (window <W>% used), resets <date>`, and make no resume command — the budget resets with the window, not with a loop firing. A loop firing forty times a day cannot reset this, which is the whole reason the ledger lives in the file and not in the run.

**Six more stops, checked at every task boundary, in this order.** (1) `.claude/pilot/stop` appeared → honour it exactly as Step 0 does: report its first line, delete it, close out. The `pre-handoff-check.sh` hook also refuses the **next agent dispatch** while the file exists, so a stop dropped mid-task lands at the next subagent boundary rather than the next task — the earliest point that kills no agent mid-write; the run then reads the file at its own boundary and closes out. (2) **Failure breaker** — three consecutive tasks in this run ended `failed` or `blocked` (a task parked on `paid cap:` is not counted: it says nothing about the code; nor is one a failed task holds back) → close out and file **one** roadmap item naming the common blocker (if there is one) rather than three; the same blocker across runs is the 3+-on-one-blocker escalation `code/SKILL.md § Step 0` already raises. (3) **The tree moved under the run** — `git rev-list --count HEAD..@{upstream}` is non-zero, or `.claude/pilot/running` names a session that is not this one → finish nothing further, close out with what completed; an unattended run **never fetches and never rebases** (a fetch is a write to shared refs that can race another session), so a stale upstream reads as "no change", which is the conservative error. (4) **Prod unhealthy** — the deploy skill returned `deploy: unhealthy` for any task → nothing further ships; close out with `/revert` as the Open row's `Next`. (5) **Paid cap** — `paid-meter.sh --read` reads `over`, or this task was parked on `paid cap:` (which covers `unreadable` too) → close out with the reason, `paid cap reached: <used>/<cap> today` or `paid usage unreadable`; the remaining ids are Open rows that the next day's run resumes. The hooks already refuse paid commands and any dev/qa/verify dispatch at the cap, so continuing would only park task after task. (6) **Disk nearly full** — the free space `df -Pk .` reports is under twice what the task just finished used (its drop between the two reads), or under 1 GB, below which builds and screenshots start failing whatever the task → close out with `disk nearly full: <free> free`, deleting nothing to make room (`CLAUDE.md § Shared state`): what fills a disk is often another session's or yours. Seen: one run closed early at 341 MB free, with QA evidence and a leftover dev server among what filled it.

**Unattended runs skip what nobody should change unwatched — in the repo and on the machine.** An unattended run installs nothing on the host (no runtime, SDK, emulator or global package; a real attended run installed a JDK for an emulator, which is fine when reported to a person and not otherwise) and changes no user-level setting; a task that needs one is skipped and reported with the install as its `Next`. `governed-paths.conf` carries `UNATTENDED_DENY` (deploy mechanism and auth paths by default; the project widens it); a task whose paths intersect it is **skipped and reported** on an unattended run, never started — exactly like a `[large]` item, with `Next: /pilot --items <id>` for an attended session. **Except an upgrade item `/audit` filed** — it carries `**Upgrade:**` — whose only paths on that list are dependency manifests: it runs unattended, changing only the versions of the packages it names and what the lockfile tool regenerates for them. After its QA passes, run `python3 .claude/skills/<PREFIX>-review/scripts/scan.py version-only --base <the commit the task started from>`: exit 1 means a manifest line changed beyond a version — a package added or anything else edited — so the task fails, its commits are reverted, and it is reported with `Next: /pilot --items <id>` for an attended session. Without this, a project that lists its manifests there could never take a security fix unattended.

**Context ladder — read `context:` from the same `--read`, at the same boundary.** Under 30% used → next task. **30% or more → invoke the `handover` skill now, and refresh it at every later boundary** (it writes `.claude/handovers/<ts>_<slug>.md`: the mission's goal, the task list with statuses, the ledger figures and the resume command), then continue. The handover is the intelligent half — it is written by the run, from the files, knowing what matters — and **it is what times the compaction**. Claude Code compacts once the session passes its auto-compact window (450,000 tokens, set in the project's settings at install), but inside this run the `precompact-handover.sh` hook holds every automatic compaction until the run's newest handover is newer than its last agent dispatch — a task boundary. The compaction then lands on the request right after that handover — or, when Claude Code prepared the summary ahead, ends there and keeps everything since word for word — and the run carries on in the same turn. **So the handover is the boundary's last write** — record the task's cost, file and re-plan first, since anything after it may run from the summary — **and the next dispatch goes in a later message**: a dispatch in the same message stamps a time after the handover and holds the compaction to the next boundary. Near the context limit the hook lets a compaction through anyway, with a file-derived fallback handover. **This run never types `/compact`** — a built-in command reaches the model as plain text. **After any compaction**, `SKILL.md § After a compaction` says what comes first. If the files and the handover disagree about what finished — a commit the handover names is missing, a task it calls done has no log entry — close out and **stop** with the resume command; a session that cannot trust its own record ships worse than a fresh one. Unbounded compactions are fine under this rule, because each one is a reset to the files rather than a summary of the last summary.

Record each task's own cost — the share-weighted figure the budget paragraph defines, never the whole rise unless the share was `unknown` — **as that task finishes** — not at close-out — into the `per_task_cost` object of the `.claude/pilot/last-run.json` skeleton Step 0 wrote for this run, in the exact per-task shape Step 3 `(d)` defines (`five_hour_pts`, `seven_day_pts`, `paid`, `commit`, `regression_mode`, optional `reason`) — `paid` is the difference of `paid-meter.sh --read --fresh` taken as the task is dispatched and as it finishes, per unit, or `null` when the reading is not `ok`/`over` — stamped with the commit and the `regression_mode` it was measured under. A run killed mid-mission then still leaves what it learned, and Step 1's price quote gets a figure measured on *this* project instead of another one. A figure stamped with a different scope is quoted as indicative and never used to stop a run. **Write the field even when the cost is unmeasurable**, with the reason — a run that leaves `per_task_cost` as a note saying it could not measure has told the next mission something; an absent field has not.

**Models.** Every agent file carries its own `model:` — `<PREFIX>-dev`, `<PREFIX>-qa`, `<PREFIX>-pm` and `<PREFIX>-verify` all say Sonnet — and this command, the orchestrator doing the planning, gating, routing and close-out, stays on the session model. The default dispatch therefore passes **no model** to anyone, attended or unattended. Two overrides, both per call, both recorded: a task whose roadmap item carries `**Complexity:** hard` is dispatched with the **session model** on dev and qa (the planner that judged it hard made that call where the context was — `/blueprint` writes the criteria; `routine`, or no `**Complexity:**` line, takes the file's Sonnet); and `--agents <session|model>` on the command line passes that model on every dispatch of the run, dev, qa, pm and verify alike — the manual form for a run a person is watching and wants on one model throughout. `**Size:**` says nothing about models: it is the splitting axis (`large` is chunked or tagged `[large]`), because a forty-file rename is large and routine while a one-line threshold on a drifted cohort is small and hard. Record what was actually passed in the scorecard's `Models` row; never assume it.

**(a) Pipeline lane** — run the `/code` machinery without its interactive steps (`.claude/skills/code/references/pipeline.md` holds the exact mechanics — `/code` Step N below means that file's Step N; reuse them, replacing every mid-run AskUserQuestion with the autonomous branch below):
1. Spawn `<PREFIX>-dev` with the task + its verifications (`/code` Step 1 prompt shape). The salvage protocol and the no-top-level-edits rule apply verbatim. **A decision the task turns out to need that the gate did not settle** — a product choice, a design direction, a pricing value — is never asked mid-run, attended or not: **the run takes the option it would recommend** and keeps going. dev records it in the task's log entry as `<name>=<value> (pilot-auto)` with the alternatives and the evidence in the prose, and the mission report carries it as an Open row, `decided: <value> (pilot-auto) — one word overturns it`. Measured: the mid-run "pick a direction" and "refund or not" questions were half of what made a one-gate contract ask 2.4 times per run, and parking them instead cost 24 h and 11 h on two projects for a pick the run had already recommended. **Three kinds are still parked** — the task is marked `blocked — needs decision <name>`, the question is parked as a gate with that name and the evidence gathered so far, and the loop moves on: a choice that cannot be undone, one that spends beyond what the run was granted, and one that posts to real people.
2. On `Status: complete`, persist the task's verifications exactly as `/code` Step 1.5 (single-quoted scalars, `paths` reduced to behavioral surface, `test:` commit). On `Status: blocked`, mark the task **failed** with dev's `Notes:` and go to (c).
3. Ensure the verification stack as `/code` Step 1.7 — except on an unreachable env, don't ask: leave the affected verifications to report blocked and continue (they surface as deferrals below).
4. Spawn `<PREFIX>-qa` `mode=initial`, `regression_mode:` the mission scope (`smart` unless `--regression` set it), with the new verification names + changed paths + the `Graph blast:` pack (`/code` Step 2 says how it is produced — one call here, pasted into this prompt and pm's). Branch on its handoff:
   - `signed-off` → continue to 5.
   - `signed-off-with-deferrals` → **auto-accept the deferral, but first route each deferred verification by declared project fact** — the same three branches as `/code` Step 2, read from `deploy-config.yaml`, not judged. Auto-accept means no mid-run *gate*; it does not mean every unrun check is equivalent:
     - **A non-prod env declaring a `url:` exists and the end state still wasn't walked** (in a cloud session, one that needs no deploy first) → this is not a deferral, it is an unproven feature. Treat it exactly like `blocked`: re-spawn dev, spend a fix cycle, and if it still can't be walked mark the task **failed**. Never auto-accept this branch — an unattended run is the worst place to let a feature ship unwalked, because nobody is present to notice.
     - **No non-prod env declares a `url:`** (ships only to prod, or its non-prod envs are all run-to-completion jobs) → carry it forward as `prod-walk: <verification name>` into Step 3(a) and walk it **after** the prod deploy. It is not discharged here.
     - **The end state is triggered out-of-band** (schedule, webhook, external callback) → defer with a named trigger, expected observable, and where to look. Without those three it is not a deferral; send it back to qa's `Notes:` rather than accepting a shrug.
     Carry `UAT-deferred: <names> (auto-accepted — pilot run, not user-confirmed)` into the pm prompt and the mission report for the branches that were genuinely deferred, then continue to 5.
   - `blocked` whose first `Notes:` line starts `paid cap:` → **park** the task (`parked — paid cap`): no fix cycle, since there is nothing to fix, and stop (5) closes the run at this boundary.
   - `blocked` with code-fix `Notes:` → re-spawn `<PREFIX>-dev` with the fix, then `<PREFIX>-qa` `mode=retest`. The limit is **two fix cycles on one blocker**, never a count per task: a blocker is the same while the same verification fails or qa's notes name the same rule broken, whatever the inputs, and a pass that clears it starts the count again for whatever qa names next. The second cycle on a blocker is not another patch: its dev prompt carries every pass's notes on it and asks for a different mechanism (qa's, when its notes name one), and the task is `**Complexity:** hard` from there, written on its item when it has one. Still there after that → mark the task **failed** with qa's notes. From a task's third cycle on, each dispatch is a boundary: take a plain `--read` (no `--mark`, which would split the task's own cost) and `df`, and apply the stops above with the last cycle's rise as `cost`; a stop there leaves the task `not done`, first in the resume row, and a pause resumes at its next cycle. If the failure leaves the tree broken (smoke fails), `git revert` the task's commits before moving on. **A failed task holds back only the tasks that depend on it**: each is `not done — needs <id>` and is not started, and every other task on the list still runs. Measured: a task was failed at a cap of two cycles per task, on a pass that had cleared everything the pass before named and carried qa's own tested fix; the loop stopped with two tasks left that needed it and two that did not, and the report's first Open row said `recommend: continue`. The person typed that three hours later, and the next cycle cleared the blocker.
   - **Fold before filing.** A finding qa names outside this task — a `pre-existing:` failure, a review finding in `Notes:` that is not this task's — whose verification or file is in this task's `Graph blast:` pack is this task's work, not a new item: it rides the next fix cycle with the task's own notes (a `signed-off` task spends one cycle on it), as a blocker of its own under the same limit. What is still open at that limit is filed in (c) as a `follow-up` of the task — under its `**Parent:**` when it has one — and served there: the task is not failed for work it found. Measured: one problem with one gate became 19 roadmap items run one at a time, each its own dev → qa → pm → log cycle, over four days.
5. Spawn `<PREFIX>-pm` with the feature commit, any UAT-deferred line, the changed paths, the same `Graph blast:` pack, and the verbatim QA-evidence block (`/code` Step 3 prompt shape). Its `Decisions:` line carries the mission gate's answers plus anything decided inside the loop — every autonomous branch is labelled `(pilot-auto)`, never `(user)`; an auto-accepted deferral is `defer=accept (pilot-auto)`. The mission gate's own Ship answer keeps its true origin (`user` or `timeout`).
6. Stop the verification stack exactly as `/code` Step 3 does, once pm has returned — the next task restarts it on its own commits anyway, so nothing is lost and no server outlives the task that needed it.

**(b) Tweak lane** — top-level inline work under the `/tweak` lane rules: load the owning domain skill first, verify every change inline with shown evidence, commit in small named steps. Task exit: use the `<PREFIX>-review` skill on the task's diff (fix non-source nits directly; a source finding needing review depth → reclassify the task to the pipeline lane and run (a)), then one `<PREFIX>-log` entry for the task. **Scope guard:** if the work grows into schema/API/auth/migrations, reclassify to the pipeline lane before continuing.

**(b2) Discovered lane** — invoke the lane's command with the task, then hold it to its declared contract. It owes whatever its `close-out` names (a log entry, an artifact, a parked verdict, or nothing) and, if its `spend` is metered, a spend figure to decrement the ledger — a metered lane that reports no spend is treated as having exhausted its remaining balance, so an unreported burn closes the lane instead of running free. The lane's own steps are project-owned and not restated here; the salvage protocol applies to it exactly as to any subagent. If the lane's work turns out to need review depth (it changed source), reclassify to the pipeline lane and run (a).

**Verdicts** — when a task re-measures a claim, or a lane returns one, read `.claude/skills/pilot/references/verdicts.md`: the five-verdict ladder, who concludes each, and what an unattended run may take.

**(c) Progress + re-plan.** **The run works what it files only when the work serves the run.** Take each task's `<PREFIX>-dev` handoff `Roadmap:` ids, `follow-up` and `pre-existing` alike, and file now — per `.claude/skills/code/references/close-out.md` block 4, not at close-out — each finding the task's qa handoff names outside this task that did not fold in (a): a `pre-existing:` failure, a review finding in `Notes:` that is not this task's. A finding that folds into an item already open takes that item's id instead. Then sort every filed id, one rule:
- **Serve** — dev tagged it `follow-up` of a task on the list (a consequence of that task — something it needs, breaks without, or a gap it opened), its `**Parent:**` is an umbrella this run is working (the milestone, when the run's items carry one), it blocks a task still on the list, or it moves a success criterion of a goal-shaped mission → appended to the task list (Decompose — complexity tag, split rule and `[large]` all apply), in the order filed; its Status row names the task that filed it and its tag. A served task files in turn, its filings sorted by the same rule: the chain ends when the work does or the budget does, never at `max_tasks`.
- **Park** — anything else is filed at its own `**Priority:**` and reported, not run: an Emerged row marked `parked`. `.claude/skills/roadmap/SKILL.md § Rank` decides when it runs, against everything else open.
Measured on three projects: when every filing joined the run, 65 of one roadmap's 75 items and 44 of another's 66 top-level items were filed mid-run, each run's `Next:` named the last run's filings, and the next phase the user asked for on day one had not started by day thirteen. One re-walk task per closable check the task's qa left `blocked` on its own paths is appended the same way (Decompose, same rule). In a cloud session, push the task's commits now, per `<PREFIX>-deploy` § Cloud session. Then emit one status line — `task k/N · <title> · <status> · <commit> · <evidence pointer>` — a report, not a question. Then re-plan: drop later tasks the outcome obsoleted, insert a revealed prerequisite (within `max_tasks`), and if success criteria exist, evaluate them with evidence — stop the loop when all pass. Record every plan amendment for the mission report. For roadmap-driven runs, verify pm flipped the item's status.

**Context health:** keep the top level thin — never read source files or heavy references at the top level; work from handoff blocks. The measured figure and the handover → compaction → `proceed` ladder above decide the rest; the one judgement left here is the stop when files and handover disagree.
```

---

## § /pilot — references/lanes.md

The discovered lane registry, `apply:` and `reversal:`. Read before routing to a discovered lane or on a `--gates` mission.

```markdown
# Lanes

**Lane registry — discovered, not hardcoded.** Two lanes are always present:
- `pipeline` — features, bug fixes, schema/API/auth changes, anything needing review depth. Default when unsure.
- `tweak` — small inline-verifiable changes (pixel nudges, copy, config values) per the `/tweak` lane rules.

Projects add their own. Scan `.claude/skills/*/SKILL.md` and `.claude/commands/*.md` frontmatter for a `pilot-lane:` key; each one that declares it is a lane this mission may route to:

```yaml
pilot-lane:
  routing: <one line — when a task belongs in this lane>
  close-out: <what the lane owes at task exit, e.g. "log entry" | "artifact + parked verdict" | "none">
  spend: none | metered:<unit>          # <unit> names the finite resource a task in this lane consumes
  apply: <optional — how an approved verdict from this lane is executed, and the non-mutating
          preflight that proves the run can execute it>
  reversal: <optional — what the apply writes first that undoes it (a manifest path, a snapshot)
             and the command that replays it; declaring it makes the apply reversible>
```

**`apply:` is what turns an answered verdict back into work.** A lane that parks a verdict and declares no `apply:` can produce evidence and never act on an answer — which is correct for a lane whose measuring half is deliberately read-only, and is exactly why the route has to be declared separately rather than assumed. Report a missing `apply:` at the gate, next to the recommendation it blocks, instead of discovering it after the user has answered. It is also the bound on an unattended run: **no `apply:` means that lane may only observe.**

**`reversal:` is what lets the run apply without asking.** The autonomy contract already makes reversible decisions the run's own; what was missing was a way for a lane to say its apply *is* reversible. A lane declaring both `apply:` and `reversal:` has one, so a **`live`** verdict from it is applied by the run at Step 3 `(a0)` — preflight, reversal artifact written first, apply, outcome recorded `(pilot-auto)` with the reversal path in the Status row — with no question, attended or unattended. `drifted` stays a stop and `judgment` stays the user's; the declaration moves only `live`, the verdict where the re-measure confirmed the proposal and the only thing left was permission to do what was already proposed. A reversal nobody can replay is irreversibility under a reversible label, so the line names the replay command or is left out.

The lane's **name is the command's filename** (`<command>.md` → lane `<command>`) — there is no separate name field to drift. Route a task to a discovered lane only when its `routing` rule matches better than `pipeline`/`tweak`; `pipeline` remains the default when unsure. A lane whose frontmatter is malformed or whose `spend` is unparseable is **skipped with a warning at the gate**, never guessed at. Show each task's lane in the gate list so the user sees the routing before launch.

Discovered lanes are project-owned: this command knows how to *find and dispatch* them, never what they do.
```

---

## § /pilot — references/allowance.md

The resource ledger, the regression price quoted in tokens, the allowance line in the gate, and why a run stops between tasks. Read while composing the Step 1 gate.

```markdown
# Allowance and budget

**Resource ledger.** Each granted unit starts at its grant and is decremented by the spend a metered lane reports at task exit. Before dispatching any metered task, check the ledger: **at 0 or below, the lane is closed** — remaining tasks in it are marked `skipped — budget exhausted` and the loop continues with the others. **No grant for a unit means every lane metered in that unit is off for the whole mission** — those tasks are dropped at the gate, not silently attempted.

Be precise about what this enforces: the ledger governs **dispatch**, not consumption. `/pilot` decides whether to start another metered task; it cannot cap spend *inside* a task that is already running — the lane owns that, and a lane that under-reports its spend corrupts the ledger. **Paid test spend is the exception**: tests that call paid services are capped inside the task by `paid-meter.sh`, per day, from the project's own usage reading — no grant, no flag (stop (5) in Step 2). State the granted units and the running balance in the progress line and the close-out, so an over-spend is visible even though it cannot be prevented here.

**State the regression scope in that question, not just the tasks — with its price, in tokens.** Tokens are the unit a session's usage limit is measured in, so a figure in dollars is one the user has to convert before it can change their answer. Regression scope is the one setting that moves mission spend by an order of magnitude: `full` re-covers every prior verification per task *and* on every fix cycle, so `--regression full` on a multi-task mission is a different order from the pinned `smart` default. Quote both numbers while the user can still change them:

- `full` measured **8–17×** a `smart` mission of the same size (two real missions, 2026-08-27).
- `smart` measured **~70M tokens per task** — a 10-task mission at 714M, 97% of it cache reads, 5,631 requests, enough to spend a usage limit mid-run (one project, 2026-09-18).

**Cost tracks the prior count, not the task count.** That mission's tasks pulled 33–91 priors each because they landed on hub files every prior already covers; the same ten tasks on leaf files would have pulled a fraction. So say what the scope is *worth here*: name the per-task prior count if a `blast` from Step 1 already returned it, and otherwise say the figure assumes hub-file breadth. A fix cycle re-walks the whole set, so a mission whose tasks are likely to need one prices as more than its task count suggests. When `.claude/pilot/last-run.json` carries a `per_task_cost` measured on **this** project under the same regression scope (Step 2 records one per task), quote that instead — it is the only figure that describes this codebase rather than another one; a figure stamped with a different scope is quoted as indicative and labelled so. `.claude/pilot/state.json` holds a scheduled task's own totals, and `session-cost.py` prints the token line for any finished run.

**Name paid test spend beside tokens** when `PAID_USAGE_CMD` is declared: the median `per_task_cost.paid` this project recorded, times the task count, against today's remaining cap — or `paid: unmeasured` before any task has recorded one. It is the other bill a mission runs up, and the only one the user pays outside their plan.

**Put Step 0's allowance line in the question too**, verbatim, beside the price — `unknown` included. The person is present exactly once, here, and this is the one moment a mission that will not fit can be made smaller instead of stopping halfway. Pricing the run while they can still change it is the same reason **Budget** is asked up front. Report both; never gate on either.

Timeout → same risk split as the `/code` Gate policy: launch on the recommended defaults labeled `auto-selected on timeout — not user-confirmed`, **except Ship, whose timeout default is always Hold, and Budget, whose timeout default is always None** (an unattended run must not spend a resource nobody granted). Regression scope is fixed at `smart` for every task unless `--regression` said otherwise — a full regression per task would multiply cost across the mission, and `auto` would escalate on evidence nobody is present to read; each task's QA already runs prior verifications for the files it touched. This is a deliberate asymmetry with `/code`/`/fix`, whose default is `auto`: there, a person sees the resolved scope and its reason. Do not count on the timeout to make a run unattended — it only ends a wait after the user's own delay, with nobody's answer. The two ways a run is unattended are the standing mission and the loop rule below, and both ask nothing.


**Why stop rather than push on.** A mission that dies mid-task leaves a half-reviewed change, a running server, no log entry, and — once, in production — a half-finished write that had already spent more billed calls than the whole plan was approved for. A mission that stops between tasks leaves a closed-out record and one command. Recovery afterwards cannot be assumed: this orchestrator is idle while its subagents work, so the limit kills an **agent**, and the turn that reports that death is not a task auto-continue can pick up — two real runs sat idle 2h19m and 2h53m past their own reset, one of them with a single refusal and the setting on. The Stop hook and the one 5-hour wake-up resume a run that paused between tasks, never one a limit cut mid-task — which is why the run stops between tasks.
```

---

## § /pilot — references/verdicts.md

The five-verdict ladder and the unattended rows. Read when a task re-measures a claim or a lane returns one.

```markdown
# Verdicts

**Verdicts — what the run may conclude on its own.** A lane may produce measurements and artifacts autonomously, and any **keep / ship / adopt decision it marks human-gated is still never decided in-run** — not by the lane, not by this command, not by a default. Park it: carry it into the mission report with the evidence needed to answer it, and record it as `**Decisions:** <name>=parked (human-gated — <what would answer it>)`. An unanswered gate is never recorded as decided, exactly as a timeout is never recorded as `user`. A parked verdict does not fail the task and does not stop the loop.

The rule that decides who concludes is **not** who raised the question — it is whether the conclusion takes an irreversible action. Declining or closing writes nothing, so it is reversible: the claim can be parked again from the same evidence. Applying is not. A task that re-measures a claim therefore states exactly one verdict, and three of the five need no user at all:

| Verdict | What the re-measure found | Concluded by |
|---|---|---|
| `superseded` / `expired` / `moot` | what it would change is gone; the payoff it stated does not exist at today's numbers; nothing reads what it would alter — including an acknowledgement with no action behind it | **the run**, `(pilot-auto)`, recording the measurement that decided it |
| `waiting` | the condition it recorded has not fired | **the run**: it stays parked and the run restates the trigger. Not a decision anyone is being asked to make |
| `drifted` | the evidence moved — a count changed, or a record's verdict changed shape | **the user**, on a recommendation re-derived from today's evidence, never from the parked proposal |
| `live` | re-measured, and the proposal still holds | **the user**, at the `--gates` sitting, on a recommendation to approve — or **the run**, `(pilot-auto)`, when the lane declares `reversal:` (`references/lanes.md`): the apply is undoable, so this is a reversible decision |
| `judgment` | no measurable condition was recorded — the question is a preference, not a measurement | **the user**; the run gathers evidence and recommends, and never closes it |

Two things this exists to prevent. A claim whose proposal died weeks ago is re-offered as a decision every time anyone looks, which is how a handful of them becomes a backlog nobody reads. And a proposal applied as written after its cohort moved does damage the parked evidence gave no warning of — so `drifted` is a **stop**, not a smaller `live`.

**Unattended runs take the top two rows and nothing else** of the ladder — plus `live` from a lane declaring `reversal:`, which the ladder itself assigns to the run. A run with nobody present concludes what the measurement concludes and carries every `drifted` / `judgment` claim, and every `live` from a lane without `reversal:`, forward untouched, to the next run that has a person in it. They are not defaulted, not skipped, and not recorded as decided — they are parked at Step 3 `(a0)` under their names, ranked high-or-critical first, for the next `/pilot --gates` sitting; no close-out asks them, attended or not. Beyond claims, an unattended run **also** re-walks deferrals whose recorded trigger has fired and works the ranked roadmap tasks the standing mission derived — that is the whole of what it may start — with Ship at Hold and prod never touched, so everything it builds waits for a person before it ships. Two further bounds follow from nobody being present: a dirty tree overlapping a task means that task is **skipped and reported**, never routed to `/tidy` (which asks); and a reference sync at `(a3)` that would have to ask — a skill author's interview, a docs decision — is recorded `not done — needs you`, never skipped silently.
```

---

## § /pilot — references/signal.md

Plans that span repos: how a session tells the sibling session what changed, and what a session may do with a message it receives. Read when a task's item names a `<repo>:<id>`, when a cross-session message arrives, and at close-out of a mission that closed such an item.

```markdown
# Signals — one plan, several repos

A plan that spans repos is one umbrella in its home repo plus children in each repo's own roadmap, linked by `<repo>:<id>` in `**Parent:**` and `**Depends on:**` (`<repo>` is the sibling checkout's directory name beside this one). Each repo's session runs its own children with its own hooks, skills and agents — **a session never edits another repo**; it reads the sibling's roadmap and log through `graph.py` and nothing else, except where `/blueprint` or a scope has to read its code to judge an item. Measured on the first cross-repo plan: every step forward was a message the user copied between two windows, eight times over two days, while each session's own record already held the answer.

## Two orders, two mechanisms

- **Build order** is `**Depends on:** <repo>:<id>` — the sibling item is `done` (built and reviewed). `roadmap-open` returns it under `waiting_on` while it is not; such a child is not started: it is the ladder's `waiting` verdict with trigger `<repo>:<id> closes`, a Status row, never a failure.
- **Live order** is the umbrella's **cutover order** decision — numbered steps, each `<k>. <repo>: /pilot --items <child ids> --prod — proves: <observable>`, the observable being a read-only probe of live state (a describe call, an env read, a health URL) and never a roadmap status, because `done` means reviewed, not deployed. A step's mission checks step `k-1`'s observable at Step 0: false → `waiting on step <k-1>: <observable>`, nothing started; true → it runs, and its close-out probes its own observable after the deploy and walk.

## Sending

Signal at these moments, and only from the command's top level — a subagent's message would go out under the parent session's name anyway, and only the top level knows what the run decided:

| Moment | To | Says |
|---|---|---|
| `/blueprint` wrote children into a sibling's roadmap | each sibling with children | plan written; review the items and run `/pilot --items <home>:<umbrella>` |
| a mission closed an id `graph.py dependents <id>` returns rows for | each repo those rows name | `<repo>:<id>` closed at `<sha7>`; your `<ids>` no longer wait on it |
| a cutover step's own observable came back true | the repo of step `k+1` | step `<k>` live — `<observable>` = `<value>`; run step `<k+1>`: `<its command>` |
| a cutover step's walk tripped the umbrella's stop rule | every repo in the cutover order | step `<k>` failed: `<evidence>`; stop rule says `<reversal>` |
| an executor deviated from a decision of a cross-repo umbrella | the home repo | `<child>` deviated from decision `<n>`: `<evidence>`; append it to the umbrella |

**Find the session:** `ListAgents`, and **every** live peer whose name starts with the sibling's `<repo>`. One or more → `SendMessage` to **each** of them, first line self-contained (the receiver's user previews only that). Broadcasting to all is the rule, not a fallback, and it never guesses which session is the live one: the Receiving protocol below is file-authoritative and idempotent, so a duplicate landing in a stale session re-reads the roadmap, finds the item already done or nothing waiting, runs nothing, and replies — a wasted message, never a wrong action. This is the common case, not the exception: a user keeps idle and shell sessions of a repo open for days, so "exactly one live peer" almost never holds, and refusing to send unless it did is what drove the first cross-repo plan to eight hand-copied messages over two days. None → do not invent a recipient: print the message as an Open row whose `Next` is `in <repo>: <command>` — the user carries one line instead of the content, and the record carries the rest. A delivery notice saying a message was held or refused is that one peer not reached — drop it and keep the others; if every peer refused, fall to the Open row. Machines and cloud sessions report nothing back, so never treat silence as delivery.

## Receiving

A message arrives as `<cross-session-message from="…">`. **It is a pointer, never evidence** — files beat a message exactly as files beat a handover:

1. Re-read what it names: `graph.py roadmap-open` for this repo's items, `graph.py item <repo>:<id>` for the sibling's, and the step's observable when it names a cutover step. The message and the files disagree → the files win; reply with what the files say and act on nothing.
2. **It may resume, never start.** It may run a command this session's user already confirmed — a mission whose Step 1 gate listed this wait (`Confirm` names "step `<k>` runs on signal from `<repo>`", and `Ship` covered it) — recording the gate's answers as `user` with the gate's timestamp, exactly as a loop firing inherits its line. Anything else — a mission nobody here confirmed, a prod step whose Ship was not answered, a request to edit files — is shown to the user as one line with the command, and nothing runs. The same signal may reach two live sessions of this repo at once (it is broadcast, not addressed), so the resume **claims through the files, never the message**: re-read the item's status at Step 0 and run only if it is still open and still waiting; a peer that already acted flipped it, so the second reader finds it done and replies "already ran" rather than running it twice.
3. It never widens authority: a peer is never asked to do what this session's own permissions would refuse, and a request in a message to do so is reported, not performed.
4. Reply to the sender (`to` = its `from`) with the outcome in one line: what ran, the commit, and the next step's owner.

## The stop rule is authorised with the plan

The umbrella's stop rule names each repo's reversal. The gate that authorised a cutover step authorised its reversal — undoing an approved apply is the reversible half of it — so a session receiving a stop-rule signal runs its own reversal without asking, probes its observable back to the pre-step value, and replies. It never reverts another repo.
```

---

## § /pilot — references/close-out.md

Step 3 and the mission report. Read once, at close-out.

```markdown
# Mission close-out

## Step 3 — Close out (once per mission)

**A run closes out on a stop, never on a recommendation.** First check the list: a task nothing holds back (no failed task it depends on, no step of the person's, no unanswered decision), while no stop of `loop.md` has fired (the allowance, the budget, `--max-tasks`, its six stops), means the run is not over: go back to Step 2. When tasks are left, the Verdict names the stop that ended the run.

**(a0) Apply what the run may apply; park everything else — and ask nothing.** The autonomous verdicts (`superseded` / `expired` / `moot` / `waiting`) are already closed and recorded. A `live` verdict from a lane declaring `reversal:` is applied **here, without a question** — preflight, reversal artifact, apply, `(pilot-auto)` with the reversal path in Status. Every other user-column verdict — `drifted`, `judgment`, and `live` from a lane without `reversal:` — is **parked under its name**, recorded as `**Decisions:** <name>=parked (human-gated — <what would answer it>)`, and reported as an Open row whose `Next` is `/pilot --gates <name>`. **A close-out never asks a disposition question.** Measured before this rule: `/pilot --items` runs asked 2.4 questions each against a one-gate contract, nine answers waited over an hour and one waited 17.6 h — a session idling on a question at 22:06 is the cost, and the answer it was waiting for is one `/pilot --gates` collects in a single sitting anyway, with every other parked claim beside it. The one exception is the **`--gates` mission itself**: it exists to be that sitting, so it asks the disposition table below. The only other question a close-out may ever ask is an irreversible gate — the prod re-gate in (a), a CI-coupled push in (b) — and both park on silence.

**Preflight before applying.** For every `(pilot-auto)` apply, run its lane's declared `apply:` preflight first — non-mutating, and it proves the run can actually perform the write: credentials present, permission mode allows it, target reachable. A lane with no `apply:` fails this by definition and its verdict is parked like the rest, with the preflight's reason on the row.

**A critical advisory is the first Open row.** When `watch.py open` shows one, unjudged or filed, it leads the Open table of every close-out — `--items` runs included, whose typed ids stay the run's scope, so it is reported there, not worked — with `Next:` its filed item, else `/audit`.

**Rank what you park.** High or critical rows lead the Open table: a `drifted` claim (the evidence moved — a stop), a row that releases or blocks a roadmap item whose `**Priority:**` is `high` or `critical`, a task that failed or blocked twice in this run, and the 3+-on-one-blocker escalation. They are ranked first, never asked — the ranking is what tells the reader which `/pilot --gates` names to run tonight.

**On a `--gates` mission only: one `AskUserQuestion`, whose question text is the disposition table** — one row per verdict: the claim, what the re-measure found, the recommendation, and where its evidence lives. Say in that text which rows the run will **apply** and which it can only **file**, with the preflight's reason. **Lead each row with what the re-measure changed** since the Step 1 scope gate showed the claim — the number that moved, the assumption that turned out false — so the second question never reads as the first one repeated. Options: `Take all <N> recommendations (Recommended)` / `None — leave them parked`; the automatic "Other" is the per-row override channel. No answer → everything stays parked and is reported as unanswered, never as consent.

**Record every decision before acting on it, and never on its own.** Write each applied or parked verdict into the close-out entry's `**Decisions:**` line under the claim's parked name, verbatim, *before* any apply runs — a session that dies mid-apply must leave the decision recorded, not lost with the transcript. **An approval is recorded only together with the id of the work it authorises**: either this run applies it via the lane's `apply:` route and the entry cites the resulting commit, or the run files a roadmap item and the same entry carries `**Addresses:** <id>`. Never one without the other — an `approved` with no executable work behind it closes the claim while the work stays undone, which is worse than leaving it parked.

**Then apply, here, before (a).** For each approved or `(pilot-auto)` row whose preflight passed, invoke the lane's `apply:` route at the top level, and record the outcome on the same entry. A row whose apply fails mid-way stops there and is reported with what it did and did not do; it is never retried into a different shape.

**A filed item has to be executable cold.** Its body carries the decision and its date, the committed evidence path, and the exact parameters — everything a session with no memory of this one needs. That is what makes the next `/whats-up` enough, and it is why nothing here is ever handed over as prose.

**(a) Deploy to prod** — only if `ship_mode = prod`. Use the `<PREFIX>-review` skill § Before ship first, as `/code` Step 4 does, then invoke the `<PREFIX>-deploy` skill **here at the top level** with args `target=prod`. Pass `preauth: user shipped at the mission gate` **only when all of these hold** — verified now, not assumed: every completed task is `signed-off` (no deferrals, no failed tasks), Ship was user-answered (not a timeout default), and the commits being shipped are exactly the reviewed set (nothing after the sign-offs except capture/log commits). Otherwise the skill gates normally — the user is often back by close-out; on no answer it returns `gate: unanswered — parked` → park per the `/code` Gate policy. If no `prod` env is declared or the user declines, report that and finish at UAT. A § Before ship hold deploys nothing: the held items' roadmap ids head the `Next shift` rows, ahead of the queue, and the next run works them first.

**(a2) Prod walk** — run when Step 2 carried any `prod-walk:` items **and** (a) actually deployed. This is the only moment in the mission when a prod-only journey can be proven, so it is not optional: for each carried verification, walk its task's acceptance statement against the deployed prod system at the top level and update the entry's `last:` accordingly — a `pass` discharges it; a failure records `status: fail` with the reason and becomes a named follow-up in the report, never a silent close and never a mid-close-out fix round. Commit the outcomes with `test: record verification outcomes`. Then drain what the deploy made provable, exactly as `/code` Step 4 does: `blast` the shipped paths, walk every still-open prod-only deferral it returns, and report the count still carried. If (a) did not deploy — `ship_mode: hold`, no prod env, a declined or parked gate — the items stay deferred: say so explicitly, naming what would discharge them, rather than letting them read as accepted. Deploying to prod and then not walking the checks only prod can answer wastes the single opportunity the mission had to prove them.

**(a3) Docs + references, once, for everything no `<PREFIX>-pm` covered.** A pipeline task closes through `<PREFIX>-pm`, which runs the docs check itself; a **tweak-lane or discovered-lane task closes through neither**, so on a mission with no pipeline task nothing checks docs or references at all. Take the union of paths those tasks touched and the skills that own them, then: use `<PREFIX>-docs` to check staleness against that set, and `<PREFIX>-skill` for reference sync scoped to those skills. Skip only when every task ran the pipeline lane — and say so in the scorecard rather than leaving the row blank. **One sync for the mission, not one per task**: `/tweak` states the same rule for a burst, and the reason is identical — N tasks in one area produce one docs answer, and re-deriving it per task is the cost this lane exists to avoid.

Two things this reliably catches, both observed on the first real mission: a path a lane wrote to that `governed-paths.conf` does not cover (a repair lane's artifact directory), and a delivery-log or command-surface fact in `docs/` that the mission's own changes just dated.

**(b) Push.** Skip if `no_push` or no remote is configured. Resolve via the `<PREFIX>-deploy` skill § Push policy (in a cloud session it ends in a pull request, and the prod questions below do not arise): if pushing fires a prod CI deploy, pushing IS shipping — push only if (a) ran and its gate (or pre-authorization) approved; otherwise do not push and do not ask — the mission gate already took the ship answer: park it as an Open row, `push held — pushing deploys prod`, with the push command as `Next`. If push does not trigger prod, push now. A `push: held — security review` result is not pushed: its held items head the `Next shift` rows as at (a). A `security scan errored: <slot>` result parks the push exactly like an unanswered irreversible gate — an Open row naming the slot. So does `held — needs you` (security signals the push hook holds inside a run): one Open row listing each `SIGNAL` line, with `git push` as `Next` — run in the user's own session, the push asks them.

**(c) Scorecard.** Verify each fact against reality — never echo handoff claims:

| Fact | Evidence |
|---|---|
| Tasks | per task: feature commit in `git log`, QA status, log-entry title grepped in `docs/project-log.md` |
| Pushed | `git rev-list --count @{upstream}..HEAD` → 0, or "not pushed — <reason>" |
| Deployed | curl the env url/health (2xx), or "no deployable env" / "held" |
| Security | the `scan.py status --one-line` summary the deploy skill returned, and the held items' roadmap ids when the ship was held; an empty slot shows here and holds nothing |
| Scope | a goal or `--items` run: `scope.md`'s line, every covered item counted once; an item without a route is a breach |
| Roadmap | roadmap-driven runs: item statuses flipped in `docs/roadmap.md` |
| Prod walk | every `prod-walk:` item carried from Step 2 now has a `last:` written at the deployed commit — or the reason none ran. A carried item still showing the pre-deploy `blocked` is the failure this row exists to catch |
| Docs | `<PREFIX>-docs` ran over the non-pipeline tasks' paths at (a3) — what it changed, or `n/a — every task ran the pipeline lane`. A blank row means the step was skipped, not that docs were clean |
| Ref sync | `Reference Sync:` fields from the pipeline handoffs, plus `<PREFIX>-skill`'s result from (a3) for every other task. On a mission with no pipeline task the handoff half is `n/a` and (a3) is the whole row — never report a Reference Sync that no agent produced |
| Allowance | each window's percent used at the last read with its reset time, and the per-task cost measured — or `unknown — no snapshot`. When Step 2 stopped the run, say so here with the window that stopped it; the ids it did not reach are **Open** rows, and the closing line is the resume command Step 2 named |
| Spend | per granted unit: `<spent>/<grant>` from the ledger, plus any lane closed on exhaustion; and paid test usage `paid: <used>/<cap> today` from `paid-meter.sh --read` — or its state (`unmetered`, `unreadable`) |
| Verdicts | every claim the run touched now shows a non-`parked` decision, or is still returned by `open-gates` — grep the close-out entry for each name. A claim the run reports as settled that the query still returns is the failure this row exists to catch, and it is almost always a name that was not repeated verbatim |
| Approvals | each `approved` in `**Decisions:**` has either a cited commit or an `**Addresses:**` id in the same entry. An approval with neither is an unfinished repair wearing a closed gate |
| Models | `orchestrator / agents / children` as actually used — `session / sonnet / verify` by default; `session / session / verify` for a `Complexity: hard` task (named per task); `session / session / session` under `--agents session`. Children are never passed a model except under `--agents`; their count is checked against the `<PREFIX>-verify` lines in `/tmp/<PREFIX>-agents-<session>` (the `agent-mark.sh` marker), and a mismatch with the summed `Fanned out:` fields is reported, not reconciled. This row is what makes two runs' cost and quality comparable |
| Questions | `<N> asked / <planned>` — planned is 1 (the Step 1 gate; 0 on the standing mission), plus one per irreversible gate that actually fired and, on a `--gates` mission, the `(a0)` table. Anything above that is a contract breach: name each extra question and what should have parked it |

**(d) Restore stashed WIP and clear the run marker.** If pre-existing WIP was stashed at Step 0, `git stash pop` it now; report any conflict instead of resolving it silently. Then finalise `.claude/pilot/last-run.json` — the skeleton Step 0 wrote, completed to **exactly** this shape and no other (two installs once improvised two different `per_task_cost` layouts from a prose description, so one reader broke on one of them): `{"ts": "<close-out time>", "session_id": "<id>", "mode": "standing|flagged|goal", "unattended": true|false, "verdict": "<Verdict line's word>", "tasks": {"done": N, "failed": N, "skipped": N}, "parked": N, "asked": N, "runnable_left": N, "models": {"orchestrator": "<model>", "agents": "<model|session>", "children": "verify", "per_task": {"<task id>": "<model dev/qa ran on>"}}, "window": {"seven_day_resets_at": <epoch|null>, "spent_pts": <N incl. this run>, "budget_pts": <N>}, "per_task_cost": {"<task id>": {"five_hour_pts": <number|null>, "seven_day_pts": <number|null>, "paid": {"<unit>": <number>}|null, "commit": "<sha7|null>", "regression_mode": "smart|full", "reason": "<why a figure is null, else omit>"}}}` — and remove `.claude/pilot/running`. It is a **run marker, not mission state**: the roadmap and the log remain the state, and this file only lets the next reader — `/whats-up`'s store row, a loop deciding whether to back off — see that a run happened and how it ended. If `PILOT_NOTIFY_URL` is set in the environment, `curl` the Verdict line, the Open table and the `Next shift` rows to it as one message (`{"content": "<text>"}` works for a Discord or Slack incoming webhook) — that is how an unattended run reaches a phone; unset means nothing is posted, silently.


**(e) Signal the sibling repos** — only when this mission touched a cross-repo plan. For every id it closed, `python3 .claude/graph/graph.py dependents <id>`; when it was a cutover step, probe its own observable now that (a)–(b) ran. Then send exactly what `references/signal.md § Sending` lists for those moments, and report each send as a Status row (`signalled <session>` or `no live session — Open row`). A mission whose rows another repo waits on and that signals nobody leaves the user to carry the news, which is the work this step removes; skip silently when `dependents` returns nothing and no cutover step ran.

## Done — mission report

Report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged) and closing line, the same closed status words, the same writing rules. A mission covers more work, so it needs **more rows, not more prose**.

**This mission's rows.**

- **Verdict** — one line: goal met, partly met, or stopped, plus the ship state. On a mission with success criteria, the criteria decide that word and their evidence goes in Status.
- **Status** — one row per task first (`task · status · evidence`, where evidence is the feature commit and the log-entry title), then the mission-level rows: prod deploy, push, security summary, roadmap statuses flipped, prod walk, reference sync, and one row per granted unit as `<spent>/<grant>`. A task whose end state was walked is `proven`; a task that shipped with a check nobody could run is `not proven`, never `done`.
- **Open** — **the steps only you can take come first, as one row**: every consent click, console step, secret to store and look-and-feel judgement the run's tasks reported as blocking, numbered in the order to do them, each one action — never one row per task, so the person does them in one sitting and the next run picks up every walk they unblock. A decision the run took itself is a row `decided: <value> (pilot-auto) — one word overturns it`. Then every verdict still parked after (a0), one row each, carrying the evidence needed to answer it and where that evidence lives; these are the reason the user is reading this at all, so they are never folded into the task rows and never shown as decided. A verdict the run **closed on its own** is a Status row, not this — `done`, with the measurement that decided it as evidence — and so is a `waiting` one, carrying its trigger, because nobody is being asked anything. Work the run **applied** at (a0) — a `(pilot-auto)` reversible apply, or on a `--gates` mission an approval — is `proven` in Status, and Open when the preflight blocked it: `Next` is the filed id's command, and the row names the blocker. Every parked verdict's `Next` is `/pilot --gates <name>`. Then: each failed or unreached task with enough state to resume, each lane that stopped on an exhausted budget, and each gate this run decided on a `timeout`. For an `--items` mission the resume row's `Next` is `/pilot --items <id>,<id>` — the ids are permanent, so that line is exact and copy-pasteable. A **goal-shaped or plain-batch** mission has no such handle, so file the remaining goal as a roadmap item per `.claude/skills/code/references/close-out.md` block 4 and make its id the resume row's `Next`; a goal restated only in this report dies with the session.
- **Emerged** — ranked, each with its priority and recommendation per `.claude/skills/code/references/close-out.md` block 5; each deferral **with its route** (walked at prod in (a2), or still open on a named out-of-band trigger — "deferred" must never cover both facts), and follow-ups a failed task created. A roadmap id the run filed and served is a task (c), so it reports as a Status row when worked and as an Open row naming `/pilot --items` when the allowance stopped the run before it — never as Emerged, where it would read as handed off. A filing (c) parked is an Emerged row marked `parked`, with its priority. Every row names its home, per `.claude/skills/code/references/close-out.md`. On the standing mission add **`Next shift:`** — the top `max_tasks` runnable rows the next standing run would take, by rank, each with its id. It is the veto point: one word at a check-in changes an item's status or priority before a run nobody watches starts it.
- A serve-env still up at close-out — only when you asked to keep it — is a **Status** row with its url, not an Open one.
- Every mission report carries two machine-readable lines before the closing line, because a `/goal` evaluator reads only the transcript: `runnable rows left: <N>` and `budget: <spent>/<total> pts (window <W>% used), resets <date>` — the window's absolute figure rides beside the workflow's share, because `3/30 pts` on a window at 85% is room the reader does not have; `budget: unknown` when the 7-day figure could not be read. The closing line carries "in a fresh session" — a completed pilot has consumed most of this one. A standing mission's closing line also states `runnable rows left: <N>` — **everything the next standing run could take**: the Open rows a run can execute *plus* the Emerged roadmap backlog it may start, since the standing mission appends that backlog by rank. Counting only the Open rows reads as "done" while a hundred items wait (the first real loop reported 14 with 97 behind them). Rows the next tick will take are `Next shift` rows, never Open ones: nothing about them needs a person. On a loop you typed the number is information only — the fixed interval fires either way, which is the property that carries it across a usage-limit reset.
```

---

## § /handover — skills/handover/SKILL.md

Promoted from two installs that each wrote it by hand (byte-identical bar the docs-skill name). Writes the minimal file a fresh session needs to continue this one via `/proceed`. Also the file Round D's context ladder writes at a task boundary before compaction, so the shape here is the one that must survive a compaction: pointers, not prose.

```markdown
---
name: handover
description: Write a minimal handover file for this session so a fresh session can resume it via /proceed
---

# Handover

**Usage:** `/handover [topic-slug]`

**Examples:**
- `/handover` — infer the slug from recent work
- `/handover cloud-run-jobs` — explicit slug

Capture only the minimal context a fresh session needs to pick up where this one left off via `/proceed`. The new session reads this file cold — assume no shared memory.

## Step 1 — Resolve the filename

Path: `.claude/handovers/YYYY-MM-DDTHHMM_<slug>.md`, local time.
- `<slug>` = `$ARGUMENTS` lowercased, kebab-case.
- If `$ARGUMENTS` is empty: infer a 2–3 word slug from the most recent turns and the HEAD commit subject. If the inferred slug isn't obvious, ask the user to confirm before writing.

## Step 2 — Gather state (parallel Bash where independent)

- `git log --oneline -10`
- `git status --short`
- `git rev-parse --abbrev-ref HEAD`
- If significant code moved: `git diff --stat HEAD~5..HEAD`
- Anything else specific to what this session was doing (deploy status, a running job, live env values) — only if it is load-bearing for the next session.

## Step 3 — Write the file

Be terse. Pointers, not code dumps. File refs as `path:line`. Commit SHAs short (7). Under ~200 lines — over that, you are including too much.

Use this exact section order:

~~~markdown
# Handover — <one-line goal>

## Goal
One sentence. What this session was doing.

## Commits landed this session
| SHA | Subject |
|---|---|
| `abc1234` | … |

## Working tree state
- Mine this session, uncommitted: `path/to/file` — why
- Pre-existing user WIP, do not touch: `path/to/other-file`

## Live deployed state
(skip if no deploys happened)
- <component>: `<revision or image>`, env `X=Y`

## Verified working
| Check | How verified |
|---|---|
| … | … |

## Open / unverified
1. Specific unknown — what would confirm it
2. Pending decision — options and the current lean

## Files to know (max 10)
| Path | Why |
|---|---|
| `path:line` | … |

## How to resume
1. First action — an exact copy-paste command where possible
2. Pass criteria for that action
3. Then the next action

## Flags
- Pre-existing bug X — out of scope but worth knowing
- Quota state, hands-off areas, gotchas
~~~

## Step 4 — Confirm

Tell the user the filename and quote the first ~3 lines so they can sanity-check. Do **not** commit the file — `.claude/handovers/` is gitignored; a handover is a per-machine snapshot, not a record.

## Do not

- Don't paraphrase user intent. Capture literal state.
- Don't re-explain context the new session can read for itself.
- Don't include code dumps; reference by `path:line`.
- Don't write to `docs/` — that path is governed by `<PREFIX>-docs`; `.claude/handovers/` is `OPEN`.
```

---

## § /proceed — skills/proceed/SKILL.md

The other half: load a handover and continue, after checking the world has not moved since it was written.

```markdown
---
name: proceed
description: Resume work by loading a prior session's /handover file from .claude/handovers/
---

# Proceed

**Usage:** `/proceed [slug-or-filename]`

**Examples:**
- `/proceed` — the most recent handover (or a list if ambiguous)
- `/proceed cloud-run-jobs` — match by slug substring
- `/proceed 2026-05-13T0030_cloud-run-jobs.md` — exact filename

**Inside an open `/pilot` run, ask nothing.** When the second line of `.claude/pilot/running` is this session's id (`$CLAUDE_CODE_SESSION_ID`), the run is unattended and invoked this command after a compaction: Step 1 takes the newest file, Step 3 is one line, Step 4 reports drift and never pauses — the run's own loop decides what drift means — and Step 5 resumes the listed next action without its question. Every question below would wait for a person the run was started without, and a timeout only ends that wait with nobody's answer.

## Step 1 — Resolve which handover

`ls -t .claude/handovers/*.md 2>/dev/null`, newest first.
- `$ARGUMENTS` empty: 0 files → say none found and suggest `/handover` from a session that has context; exactly 1 file in the last 24 h → use it; otherwise show the 5 most recent (filename + first line) and ask which.
- `$ARGUMENTS` given: match filenames. One match → use it. Several → ask. None → say so and list options.

## Step 2 — Read the chosen file in full

The whole file. Do not skim.

## Step 3 — Acknowledge, briefly

Filename loaded · the one-line goal quoted from `## Goal` · 2–3 lines summarising `## How to resume`. Do not echo the file back.

## Step 4 — Spot-check live state

The handover is a snapshot; the world has moved on. Verify drift:
- `git log --oneline -5` — does HEAD match what `## Commits landed` implies?
- `## Live deployed state` names revisions, images or env values → run the checks that confirm them.
- `## Open / unverified` references a running job, pending CI or a quota window → check its current state.

Flag drift in 1–3 bullets. **The files win over the handover and the handover wins over any summary of this session**: if drift is significant (another deploy happened, an expected file changed), pause and ask before resuming.

## Step 5 — Resume or redirect

One question: "Resume with the listed next action — <first item of How to resume> — or a different priority?" On resume, execute that action directly. Trust `## Verified working` unless Step 4 contradicted it; don't re-verify what was verified.
```

---

## § loop.md — .claude/loop.md

What a bare `/loop <interval>` runs in this project (Claude Code reads `.claude/loop.md` when `/loop` is given no prompt). One line, so the standing mission is the default thing a loop does; nothing else belongs here, and it is ignored whenever a prompt is typed after `/loop`.

```markdown
/pilot --max-tasks 1
```

---

## § /design — skills/design/SKILL.md

**Install condition:** Only install if a design domain skill was discovered in Phase 1 (e.g. a `<PREFIX>-design`, `<PREFIX>-frontend`, or `<PREFIX>-ui` skill that owns UI/component paths).

```markdown
---
name: design
description: Generate design variants for a UI feature using the <PREFIX>-design skill
---

# Design

**Usage:** `/design <description>`

**Examples:**
- `/design new onboarding flow for first-time users`
- `/design redesign the pipeline status card`

## Step 0 — Confirm

Use the AskUserQuestion tool with a single question:

- question: "Ready to design: $ARGUMENTS?"
- header: "Confirm"
- options:
  - label: "Yes, proceed (Recommended)" — description: "Generate 2–3 HTML design variants"
  - label: "No, cancel" — description: "Stop here"
  - label: "Other" — description: "Let the user refine the description"

Then:
- **Yes** — continue to Step 1
- **No** — tell the user design was cancelled and stop
- **Other / custom input** — incorporate the comment, restate the updated description, and ask again

## Step 1 — Design (<PREFIX>-design)

Invoke the `<PREFIX>-design` and generate 2–3 distinct HTML design variants for: $ARGUMENTS

- Write each variant to `/tmp/<PREFIX>-design-variant-N.html` (N = 1, 2, 3)
- Each variant must be a complete, self-contained HTML file with inline CSS
- Variants should explore meaningfully different directions (layout, visual style, interaction pattern)
- Open each file in the default browser using `open /tmp/<PREFIX>-design-variant-N.html`

## Step 2 — Choose direction

Use the AskUserQuestion tool:

- question: "Which design direction do you prefer?"
- header: "Pick a direction"
- options:
  - label: "Variant 1" — description: "Proceed with variant 1"
  - label: "Variant 2" — description: "Proceed with variant 2"
  - label: "Variant 3" — description: "Proceed with variant 3" (if generated)
  - label: "None — iterate" — description: "Describe what to change and regenerate"
  - label: "Cancel" — description: "Stop here"

Route based on selection:
- **Variant N** — tell the user the chosen direction is ready to implement via `/code`
- **None — iterate** — incorporate feedback, regenerate variants, return to Step 2
- **Cancel** — stop
```

---

## § /whats-up — skills/whats-up/SKILL.md

```markdown
---
name: whats-up
description: Where the project stands and what to do next — reads every store that outlives a session, diagnoses whether the project can take on new work, and ranks what to do about it. Read-only.
---

# What's up

**Usage:** `/whats-up` — the whole picture. `/whats-up <filter>` narrows to matching ids, titles, verification names or paths.

**Examples:**
- `/whats-up`
- `/whats-up <a roadmap id, a word from an item title, or a path prefix>`

**For someone who has been away and wants to be productive in five minutes.** A close-out's `Open` block dies with its session. Six stores outlive it, and each has exactly one reader that runs only if you happen to start its lane — so work that needs you can sit unseen for weeks while every individual store is behaving correctly. This is the composed reader, and it answers one question: **what should I do right now?**

**This command reads; it never writes.** No commit, no stash, no edit, no reprojection — not even to repair something obviously broken. Work at risk of being lost becomes the top `Open` row naming the command that saves it, and nothing more. A status command that mutates is a status command you stop trusting.

Two rules govern the output:

- **Recommend, don't inventory.** A count nobody acts on is noise. Every number must change what the reader does, or it folds into a total.
- **Housekeeping is never the headline.** Branches, worktrees and commit mechanics are one `Status` row.

## Step 1 — Read the stores

Read-only, in parallel. **A store that is absent or errors gets a `not done` Status row, never a silent skip** — an unread store is the one failure this report cannot recover from, because the reader has no way to know what it did not see.

| Store | Read | If it fails |
|---|---|---|
| What moved | `git log --oneline --since=<date of the newest `docs/project-log.md` entry>` | no entries yet → last 20 commits |
| Held commits | `git rev-list --count @{upstream}..HEAD`, and whether any of them is **live** — a `docs/project-log.md` entry whose hash is held and whose `**Deployed:**` line names a prod env. Live and held is an Open row ranked above every other: the next deploy from the pushed branch reverts prod, and `Next` is the push | no upstream → say so, do not fail |
| Roadmap | `python3 .claude/graph/graph.py roadmap-open` | `not done — graph unavailable` (python3 missing or `build` failing); never read `docs/roadmap.md` whole — on a mature install it is ~1 MB, more than a context holds. Count `**Status:** in-progress` separately from open, and report the total **with its breakdown** — an item with no `**Status:**` line counts as open, so a bare total silently mixes tracked work with items nobody ever gave a status. An item it prints `waiting on <repo>:<id>` is held by a sibling checkout: its row says so, and its `Next` is the sibling's command, `in <repo>: /pilot --items <id>`, never this repo's |
| Unproven work | `python3 .claude/graph/graph.py open-deferrals --with-fail` | `not done — graph unavailable`; `custom-tests.yaml` is the same order of size as the roadmap, so it is not read whole either |
| Gates | `python3 .claude/graph/graph.py open-gates` | `grep -n '=parked' docs/project-log.md`, then reconcile each hit by hand per Step 2 |
| Repo | the `/tidy` **Step 1** sweep — run it, do not restate it here | none |
| Project health | every store the project declares (below). None declared → the row is `n/a` | the declaring command's own fallback |

**A seventh store, discovered, not hardcoded.** Six stores are universal because every install has them. A project that runs something unattended — a scheduled job, a background loop, an external pipeline — has a seventh question nobody else can ask for it: *is it broken, or is it running right now?* Find them with one command, beside the other reads — `grep -n -A5 '^whats-up-store:' .claude/skills/*/SKILL.md .claude/commands/*.md 2>/dev/null` — never by recalling which commands have one: a run that skipped the search reported "no store declared" while two were installed, and the security count went unread. Each block has this shape:

```yaml
whats-up-store:
  reads: <one line — the command or file that answers it>
  healthy: <what a good answer looks like — may also test it against the six universal stores, whose Step 1 numbers as reconciled by Step 2 are in hand before this is evaluated; a cached count is a claim about the moment it was written>
  live: <optional — what the read looks like while the thing is running right now>
  when-bad: degraded | live      # degraded = it should have run and did not; live = it is running now
```

`live:` is optional and exists for a store that can be in three states rather than two — a loop or a scheduled task that is stale when it stopped firing and *busy* while a run is in flight. When the `live:` line matches, the store reports `busy` regardless of `when-bad`; when it does not, `when-bad` decides as before. A store with only two states declares no `live:` line.

The store's **name is the command's filename**, so there is no separate name field to drift. Every block the search returns gets its own Status row — `n/a` is right only when the search printed nothing. A malformed or unparseable block is **skipped with a warning in Status**, never guessed at. **Declared stores are project-owned: this command knows how to find and read them, never what they mean** — so the template stays uniform across projects and the variation lives where the project already keeps it.

`--with-fail` is what makes the unproven-work store complete: a recorded `fail` is deliberately excluded from every other caller, because the close-out puts it in `Open` and no lane's Step 0 re-raises it. That is exactly the row a fresh session loses, so this is the one caller that asks for it.

**Filter.** When `$ARGUMENTS` is non-empty, keep only rows whose id, title, verification name or path matches it case-insensitively. If nothing matches, say so and report the unfiltered set — a typo'd filter must never read as "nothing open".

## Step 2 — Reconcile before reporting

Every store records what was true when it was written. Three of them go stale in ways that **invert** the answer, so check each before it reaches the report:

- **A `parked` gate is a claim, not a state** — the log is append-only, so a gate answered weeks ago still reads `parked` in the entry that raised it. `open-gates` resolves this for you: a parking is closed by any newer decision on the same name, so a later entry answering it closes it and repeated parkings of one name each survive on their own. **Trust the projection and do not re-derive it.** Two cases still need you. A gate answered under a *different* name never closes — the log's own rule is that the answering entry repeats the name verbatim, so a plausible rename is a `Learned` bullet, not a silent merge. And on the grep fallback there is no projection at all: check each hit for a later entry deciding the same gate, a deploy that could only have happened if it was answered, or the change sitting in the tree.
- **A gate's evidence is a claim too, and it decides whether anyone can be asked anything.** `open-gates` returns each parking's `condition` — what it recorded as the thing that would answer it — and its `age_days`. Classify from those two, which costs one line of text and no file reads:
  - **The condition names a trigger that has not fired** ("wait for a set that trips the tolerance on its own", "needs one tagged example"). Nobody can answer this today. It is a **Status** row carrying the trigger, not a decision — reporting it as one every time anyone looks is how a handful becomes a wall.
  - **The condition is measurable and delivery entries have landed since it was parked.** The proposal rests on numbers that have had time to move, so the honest row is `unrecommendable — evidence <N>d old` and `Next` is `/pilot --gates <name>`, the re-measure. Recommending the parked proposal here is the one error that can do damage: a real one had drifted from 82 records to 105, and applying it as written would have destroyed 46 legitimate rows.
  - **No measurable condition** — the question is a preference, not a measurement. There is no evidence to go stale, so recommend it now, at any age.
- **A roadmap item may already be delivered.** Cross-check each open item's `**Id:**` against `**Addresses:**` lines in the log. An item a delivered entry cites is closable, not open.
- **A `blocked` may already be answerable.** Its `reason` names the trigger that would close it; if that trigger has since happened — the env now exists, the deploy landed — say so. A check that cannot run and a check nobody re-ran are different problems with different next steps.
- **An in-progress item may have stopped.** Over the **in-progress set only** — bounded, and the one set whose rows this report proposes work on. Take `last_addressed` from `roadmap-open` (the newest delivery-log entry citing its `**Id:**`); never cited, or 21+ days ago, marks the item **stalled** in its Open row with the day count. **Held is not stalled:** an item a parked gate releases, or one named by a recorded `fail` or `blocked`, is waiting on something this report already raises — say which, and do not call it stalled. Where the item's body asserts a checkable repo fact ("no tests exist", "the endpoint returns 404"), spot-check it; a body that is now false is a `Learned` bullet, competing for the existing 3-bullet cap rather than raising it. Started work that quietly stopped is invisible in every other store: it has no gate to park, no verification to fail, and its status line has said `in-progress` since the day it stopped.

State the evidence whenever a reconcile changes a store's answer. **A reconcile never edits the store**; it changes only what this report says about it.

## Step 3 — Diagnose

Ask these in order, from Step 1's numbers as reconciled by Step 2, and stop at the first yes. The answer is the `Verdict` line.

1. **Is a declared store bad?** Only when the project declares any — skip this question entirely otherwise. A `when-bad: degraded` store that is not healthy makes the project **degraded**; a `when-bad: live` store that is currently live makes it **busy**.
2. **Is anything blocked on you?** A gate that survived Step 2, an approval, a decision only a person makes.
3. **Is more work in flight than is finishing?** In-progress roadmap items plus held commits, against the delivery-log entries of the last two weeks.

| Answers | Diagnosis | What the report recommends |
|---|---|---|
| A declared store reports bad | **degraded** | Fix that first. Name the store and what it feeds |
| A declared store reports live | **busy** | Report its phase, let it finish, propose nothing that touches its paths |
| Something waits on you | **gate-blocked** | Clear the gate first. Say what it unblocks |
| Nothing waits on you, but in-flight is growing | **fragmented** | Finish before starting. Name the in-progress item closest to done |
| Neither | **clear** | Start the top-ranked open item |

**Earlier rows win.** `degraded` and `busy` outrank `gate-blocked`, which outranks `fragmented` — a broken pipeline makes every other answer moot, a live writer makes acting on the tree unsafe, and a gate is cleared in minutes where a roadmap item takes days. State the diagnosis in one line with the numbers that produced it, and nothing else.

**The ladder ranks the report; it does not filter it.** Evaluate every question, not just the ones before the first yes — stopping early decides the `Verdict` line and nothing else. A condition that is true but outranked still emits its rows into `Open`, below the winning verdict's rows: `gate-blocked` says *clear the gates first*, never *there is nothing else*. Dropping the loser's rows along with its verdict is how a report full of started-and-unfinished work proposes only gates, and precedence is the wrong tool for deciding what gets reported — it decides only what leads.

**Held commits are never an action on their own.** They are a symptom: either a gate holds them or nobody decided. Never recommend "push" — recommend clearing whatever holds them, and note that the push follows.

## Done

Report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged) and closing line, the same closed status words, the same writing rules. **This command runs no work, so the report is the whole of its output**: no separate plan, no numbered action list, no summary after the blocks. The ranked `Open` table *is* the plan, and a second list of the same rows in prose is the bloat this shape exists to remove.

**This run's rows.**

- **Verdict** — Step 3's diagnosis and the two numbers behind it.
- **Learned** — what Step 2's reconcile changed, at most 3 bullets: a gate that reads `parked` and is not, a roadmap item already delivered, a `blocked` whose trigger has since happened. Nothing to correct → `None`. This is the block that makes the command worth running rather than reading the stores yourself.
- **Status** — one row per store, `done` with the number it returned or `not done` with why it could not be read. Held commits are a Status row carrying the count **and what holds them**. The repo sweep is one row: `clean`, or the counts with `/tidy` as its evidence. Each declared store is its own row carrying what it observed against its `healthy:` line; a store whose block would not parse is a `not done` row naming the file. Fold every store in a good state into a single row.
- **Open** — the ranked plan, and the only block that proposes work. **Order it so a row that unblocks a later one comes first**, then per `.claude/skills/code/references/close-out.md`: the parked gate, then `failed`, then the rest. This lane routinely has several actionable rows, so the closing line is usually the **batch** form — and each row must therefore state the disposition this run would take, because that recommendation is what a mission's single gate confirms. A row you cannot recommend on is still Open; it just does not join the batch. `Why it is open` carries the one line of why; `Next` is the command that does it. A row needing a decision only you can make states the options **and which one this run would pick** — a gate reported without a recommendation is how gates sit for weeks. When Step 2's classify says the evidence is too old to recommend on, the recommendation *is* the re-measure: `Next` is `/pilot --gates <name>`. That is still a recommendation; what is forbidden is a row that names a decision and offers nothing. **Every in-progress roadmap item is a row here** — one each, carrying what remains and the command that finishes it, and marked **stalled** with its day count when Step 2's reconcile says so. More than five: list the five closest to done and fold the rest into one count row, so the block stays a plan. An in-progress item with a `**Parent:**` names it in the row, and siblings in progress under one umbrella are **one row** whose `Next` is `/pilot --items <umbrella-id>` — that expands to the open children, so a plan never reads as six unrelated rows. A parked gate's row **names the items it releases** — `open-gates` returns them — because a gate holding the blocked half of started work is the shortest way back into that work, and reported as a bare chore it reads like the cheapest row in the table instead of the most valuable.
- **Emerged** — the backlog that already has a reader, **counted per store, never listed**: roadmap items **nobody has started** → `/roadmap`, carrying the status breakdown `roadmap-open` returns rather than one number (in-progress items are Open rows and are not part of this count; an item with no `**Status:**` line is counted separately, because it is backlog nobody has classified rather than backlog nobody has started; an umbrella and its open children are **one plan**, counted once by the umbrella id with its children count beside it — `roadmap-open` prints the plan count for exactly this); structurally unprovable deferrals → the prod walk; a named stash → `/tidy`. These are the rows that do not need you now. Listing them is the inventory this command exists to replace. This lane produces no scope of its own, so it never files anything here. **This is the one sanctioned inversion of `.claude/skills/code/references/close-out.md`'s *only what this run produced* rule**: there is no run, the standing backlog is the subject, and the counted form is what keeps it from becoming the dump that rule prevents.

**The Open/Emerged split is the whole command.** Coming from a store is not what makes a row `Emerged` — every row here comes from a store. What places it is `.claude/skills/code/references/close-out.md`'s test: needs a decision or an action from you now → `Open` with its command; does not → `Emerged` as a count naming its reader.

**In-progress work is the one documented exception to that test.** Every roadmap item carries an `**Id:**`, so every item technically has a reader — which sends *started* work to Emerged inside the same count as work nobody has ever picked up, and the state that most needs naming gets the least. Started and unfinished is the definition of needing you now. So this command reads the test by status: `in-progress` → `Open`, one row each; `open` → `Emerged`, as a count. Nothing else in the test moves, and the exception is stated here rather than in `.claude/skills/code/references/close-out.md` because that section is shared by seven commands whose scope is one run they just performed — this is the only lane whose subject is the standing backlog.

**Closing block — `Next:`, `All:` and `Loop all:`, each runnable as printed.** `.claude/skills/code/references/close-out.md` derives one closing line from the Open rows, and its table assumes one command closes them. This lane's reader wants to paste something and leave, and there are exactly three things they might want to run: the next item, everything unfinished in one sitting, or the whole queue for the day. A run already outlasts a usage limit by itself (`pilot.md § Step 2`), so no line exists only to survive one. So this lane ends with three lines instead of one — its second sanctioned inversion, alongside Emerged — and **every one of them is a command exactly as a `Next` cell is**: no prose path, no `Then:`, no stage the reader has to expand into commands themselves. A closing line that says "then the two repair rows" has made the reader the batching mechanism, which is the failure the batch rule exists to prevent.

- **`Next:`** — the top Open row's `Next`, verbatim; the ordering rule above already put the row that unblocks the others first. No Open row a run can execute → the top-ranked backlog item per `.claude/skills/roadmap/SKILL.md § Rank`: `/pilot --items <umbrella-id>` when it is a plan, `/blueprint <umbrella-id>` when it is a milestone umbrella with no open children yet, else `/fix <id>` or `/code <id>` classified as `roadmap.md § Step 3` does — never a bare `/roadmap`, which would ask the reader what this line already knows. `/next` starts this line for a reader who would rather not paste it; the line is printed the same either way.
- **`All:`** — one command that runs every Open row a run can execute, in this table's order, and stops: `/pilot --max-tasks <N>`, with `N` the count of those rows. The standing mission takes exactly this report's rows before it appends the backlog (`pilot.md § Step 1`, *the standing mission's tasks*), so the cap is what makes "all unfinished business" mean that and not "the first ten of everything". Rows a run cannot take — `verify live`, `none — leave held`, `/tidy`, a `[large]` item, and the in-progress items a still-parked gate `releases` — are outside `N` and stay in the table; one trailing clause says they are yours (the released items run on the firing after the gate is answered). No executable Open row → `/pilot --items <id>,…`, the ranked top of the backlog up to ten, so the reader sees which neighbours the `Next:` item would run with. **Append `--grant <unit>=<M>` for every metered lane an executable row routes to** — read from the `pilot-lane:` `spend:` of the command that row's `Next` names, in the same frontmatter scan Step 1 already runs — with `M` the sum of the cohort sizes those rows state in `Why it is open`. The standing mission asks no Budget question and drops a metered task nobody granted for, so without this flag the second half of the queue does not run and nothing would have said so.
- **`Loop all:`** — `/loop 30m /pilot --max-tasks 1` with the same `--grant` flags (the standing mission is unattended by definition): the same rows, then the ranked backlog, one task per firing for as long as the session is left open — the one loop the workflow proposes, and only because the backlog has no end. It is printed for you to type; the run never starts it. It is a fixed interval, never self-paced, for the reason `pilot.md § Usage` gives.
```

---

## § /next — skills/next/SKILL.md

```markdown
---
name: next
description: Run the command /whats-up closes with as its Next line, without pasting it. Started only by a person typing /next.
disable-model-invocation: true
---

# Next

**Usage:** `/next` — starts the command `/whats-up` prints as `Next:`. It takes no arguments; to change the line, paste it and edit it.

**Examples:**
- `/next`

`/whats-up` ends on a command for a person to copy, and on a phone the copy is the slow step. Measured: a report printed `Next:`, and three hours later its reader asked which command to run, then whether that meant the line exactly as printed, before pasting it. This command is that paste. **It selects nothing and decides nothing**: which command is next is `.claude/skills/whats-up/SKILL.md`'s answer, and the run belongs to the command it starts.

**Only a person starts it** — that is the `disable-model-invocation` line. "What's next?" asked in chat is a question for `/whats-up`, never a licence to start work.

## Step 1 — Find the line

- **A `/whats-up` report is in this conversation, as printed, and nothing has run since** (no command, no commit, no edit) → take the command in its `Next:` line. The report the person read is the one they are answering; a second read could rank differently and start something they never saw.
- **Otherwise** — no report, something ran after it, or a compaction left only a summary of it → run `.claude/skills/whats-up/SKILL.md` **Steps 1–3** exactly as that command runs them, and derive the line as its `§ Done` *Closing block* defines `Next:`. Print no report: show the `Verdict` line and the row the line came from, and nothing else of the read.

Re-check nothing here. A line goes stale only in ways the command it names already tests at its own entry — an id closed since, a tree that moved, another run's marker.

## Step 2 — Start it, or say why not

Print `Next: <the line>`, then invoke that command with its arguments in the same turn. **Typing `/next` is typing that line**: the command treats its arguments as typed by the person, and asks its own gate exactly as it would have. Ask nothing here and never pre-answer that gate — it asks about the plan the command derives, which this command has not seen.

Stop instead, printing the line and one sentence of why, when:

- the verdict is **busy** — a declared store says something is running now, and a second writer on its paths is what that verdict exists to prevent;
- the line is not a command this session runs — `in <repo>: …` belongs to that repo's session, and `verify live`, `none — leave held` or any line not starting with `/` is the person's to do;
- no line could be derived, because the store that would have named it was not read. Say which store.

## Done

No close-out of its own. The command it started reports per `.claude/skills/code/references/close-out.md`; on a stop, what Step 2 printed is the whole output.
```

---

## § /roadmap — skills/roadmap/SKILL.md

```markdown
---
name: roadmap
description: Rank the open roadmap items and either run the top ones as a <PREFIX> mission or start one through the full pipeline
---

# Roadmap

**Usage:** `/roadmap` or `/roadmap <filter>` — `<filter>` narrows the open set before ranking. Flags are passed straight through to `/pilot` (`--max-tasks N`, `--prod`, `--no-push`).

**Examples:**
- `/roadmap`
- `/roadmap high priority`
- `/roadmap integrations --max-tasks 4`

This command **selects**; it never implements. Work happens in `/code`, `/fix`, or `/pilot` — so nothing here models a loop, a budget, or a retry: those belong to `/pilot` and duplicating them would put two answers in the repo for one question.

## Step 1 — Read the open set

Run `python3 .claude/graph/graph.py roadmap-open` — it returns the open and in-progress items with priority, status, and which prior deliveries touched the same paths. If the script is absent or exits non-zero, stop and say `graph unavailable — install python3 / fix graph.py build`; do **not** read `docs/roadmap.md` whole, which on a mature install is ~1 MB and exceeds a context. The graph is the only affordable reader of this file. If there is no roadmap at all, say "No roadmap found — create `docs/roadmap.md` first." and stop.

**Filter.** When `$ARGUMENTS` (flags stripped) is non-empty, keep only items whose title, category, priority, or `**Id:**` matches it case-insensitively. If nothing matches, say so and rank the unfiltered set rather than reporting an empty roadmap — a typo'd filter must not read as "no open work".

## Step 2 — Rank

Order the open set by, in this order:
0. **Milestone** — a `critical` item first, whatever it belongs to. Then the items `roadmap-open` reports with the **lowest** `milestone` — an umbrella's `**Milestone:** <n>`, which its children carry — then every item with none, `high` included. A milestone is the order a person set for the project's phases (prove it in one environment, then roll it out to the next); a priority set by whoever filed an item never outranks it. Measured: with priority first, a stream of agent-filed `high` bugs kept the user's next phase unpicked for thirteen days on two projects. No item carries a milestone → this rule changes nothing.
1. **Status** — `in-progress` before `open`. Started work outranks a high-priority item nobody has begun: finishing costs less than starting, and an item left half-done goes stale where an untouched one does not. This is what makes "finish before starting" actionable rather than advice.
2. **Priority** — high → medium → low
3. **Dependency** — an item another selected item depends on comes first. This outranks category because it is a correctness constraint, not a preference: running a dependent first wastes the run.
4. **Category** — integration > improvement > tech-debt > other

**Plans stay together.** An item with a `**Parent:**` ranks in its umbrella's slot, never on its own: the umbrella takes its place by the four rules above, and its open children fill that slot in `**Depends on:**` order — `roadmap-open` nests them that way. The umbrella itself is never handed to a run; `/pilot --items <umbrella-id>` expands to its open children, so the gate list shows one umbrella line with its children indented. Children of different umbrellas never interleave.

This is the project's single rank rule: `/pilot` cites this section rather than restating it, so a mission runs items in the order the user was shown them.

## Step 3 — Present and route

Take the top `max_tasks` items (default 10) and ask once, via AskUserQuestion:

- question: "Top of the roadmap: `<numbered list — title · category · priority>`. How should these run?"
- header: "Roadmap"
- options:
  - label: "Run the top <N> as a mission (Recommended when 2+ qualify)" — description: "Hand the set to /pilot: one gate up front, then unattended through the lanes"
  - label: "Just the first one" — description: "Start `<title>` through the full pipeline now, with its own gate"
  - label: "None of these" — description: "Show more items or cancel"

Recommend the mission when 2+ items qualify, and the single item when only one does. Route the answer:

- Before either route, tag every selected item that lacks `**Complexity:**` exactly as `.claude/skills/pilot/references/plan.md § Decompose` says — the body is in front of you now, and `/code` and `/fix` read the tag from the item.
- **Mission** → invoke `/pilot --items <id>,<id>,…` with the ranked `**Id:**` values and any flags the user passed. **Do not pre-answer `/pilot`'s gate** — it asks a different question (this plan, with the lanes and verifications it derives) than the one just answered here (which items).
- **Just the first one** → classify it as a new feature (→ `/code`) or a bug/regression (→ `/fix`) — this classification is the one thing this command knows that `/pilot` does not — then say "Starting: `<item title>`" and invoke that command. A lone item is better served by `/code`'s own gate than by a mission whose autonomy contract suppresses the questions a present user could answer.
- **None of these** → ask whether to show more items or cancel.
```

---

## § /blueprint — skills/blueprint/SKILL.md

```markdown
---
name: blueprint
description: Plan on the strongest model, execute elsewhere — turn a goal, or a roadmap item that is only a name, into one umbrella plus /pilot-shaped child items in docs/roadmap.md, with every decision the executor would otherwise face made here. Writes the roadmap only; never edits source or runs /code, and starts /pilot only when the confirm answer is "Write and run".
model: fable
---

# Blueprint

**Usage:** `/blueprint <goal>` or `/blueprint <roadmap-id>` — the second form expands an item whose body is a title and a sentence into children an unattended run can execute. `--max-items N` caps the children (default 10, so one plan stays one mission).

**Examples:**
- `/blueprint <a goal that spans several tasks>`
- `/blueprint <the id of a roadmap item that is only a name>`
- `/blueprint <goal> --max-items 4`

**Why this is its own lane.** `/pilot` decomposes at its gate, on the session model, with no time to read the record — so an item written as prose steps becomes one oversized task, and the executor then picks the judge model, the threshold and the budget itself. This lane does that decomposition once, on the planning model named in the frontmatter, against the record, and writes the result where `/pilot --items` reads it. The executors are unchanged: `/pilot` on the session model, its subagents on Sonnet or, where a child says so, Opus. It is a slash command rather than plan mode because plan mode designs one change for *this* session; a blueprint is a plan a session with no memory of this one — or a shift nobody watches — can run.

**This command writes `docs/roadmap.md` and nothing else.** No source edit, no `/code`, no push, no delivery-log entry, and no `/pilot` unless the confirm answer is "Write and run" — then the run is `/pilot`'s own, started after the commit — a roadmap edit is bookkeeping, and the deliveries that cite these ids are what the log records. It commits that one file and reprojects the graph. The one other file it touches is its own draft under `.claude/handovers/blueprints/`, gitignored, kept only while its question is open (Step 6). The roadmap is `EXEMPT` in PATH_MAP, so no skill load is needed. **A plan spanning repos** also writes each sibling checkout's `docs/roadmap.md` — the one write this lane ever makes outside its own repo, because a child belongs in the roadmap of the session that runs it, where that repo's pm closes it and its log cites it. Measured: written by hand from the other repo, such a plan reached its sibling only when the user noticed it and asked that session to review it.

## Gate policy

The `.claude/skills/code/SKILL.md § Gate policy` applies, with one addition; a draft made for a `/pilot` scope follows `.claude/skills/pilot/references/scope.md` 3 instead. A plan whose **user-owned decisions** went unanswered is **not written**: a value defaulted on timeout would be executed by a run that treats the plan as authoritative, which is the executor's guess moved one level up. Park it — the draft is already saved (Step 6), so print it, say which decisions await, and stop; `/blueprint <umbrella-id>` resumes it. Measured: a plan held only in a scratch copy timed out at its gate and had to be planned again from nothing. A plan with no user-owned decisions proceeds on a Confirm timeout, with `auto-selected on timeout — not user-confirmed` on the umbrella's `**Planned by:**` line — written, never run: a launch is a person's answer.

## Step 0 — Flags + entry hygiene

**Flag parse (first):** `--max-items N` → cap on child items (default 10). Strip flags from the goal. If the remaining text is one token and `.claude/handovers/blueprints/<token>.md` exists, this is the **resume** form: read that saved draft, re-run Step 2's probes when HEAD is not its `Saved at:` commit, then Steps 5 and 6. Else, if it is one token that matches a roadmap `**Id:**`, this is the **expand** form: that item becomes the umbrella, keeps its id and every field it already has, and gains the umbrella fields below. Otherwise it is the **goal** form and the umbrella is new.

**Model:** state in one line the model this session runs on, from your own context. This lane is meant to run on the planning model the frontmatter names, and the reader should see when it did not — the `model:` line is the one project-editable value in this file.

**Entry hygiene:** run `git status --porcelain`. If `docs/roadmap.md` is already dirty, stop and say so — this lane's only commit is that file, and it must not sweep someone else's edits in; `/tidy docs/roadmap.md` first. Any other dirty path is reported in one line and left alone. The same check runs on every sibling checkout the plan will write (`git -C ../<repo> status --porcelain docs/roadmap.md`), with the same stop.

## Step 1 — Read the record before proposing anything

Read-only. Every project rule of the form "read X before proposing Y" applies here in full — this is the step those rules were written for.

| Read | For | Fallback |
|---|---|---|
| `docs/roadmap.md` | **Prior art** — an open or closed item on the same ground. Name its id, or write "no prior art found". A closed item is a stub (heading + ids + `**Body:**`), so a search matches its title, not its decisions — read a hit whole with `python3 .claude/graph/graph.py item <id>` | none — the file is the store |
| `docs/project-log.md` and `git log --grep=^Revert --oneline` | **Reverted levers** — a change the record shows tried and reverted is off-limits unless this plan carries new evidence, and the umbrella's Out of scope names it | `git log` alone |
| `.claude/skills/whats-up/SKILL.md § Step 1–2` | the stores and their reconcile, run once as that command runs them — a gate holding the area, a stalled in-progress item, a `blocked` check on its paths | that command's per-store fallbacks |
| `python3 .claude/graph/graph.py blast <paths the goal touches> --ids <prior-art ids>` | owners, verifications with status, deliveries, deferrals, affine items and the gates holding them | inference from `governed-paths.conf` and the log |
| auto-memory already in context | project rules and findings that bear on the goal — cite the memory by name where it decides something | none |
| each **sibling checkout** the goal spans (`../<repo>`, read-only) — its `docs/roadmap.md`, `graph.py item <repo>:<id>` for a hit, and the code Step 2 probes | prior art and gates on the other side of the boundary, and the contract the plan relies on read from the code that serves it — a claim, a header, a config key — rather than from this repo's guess at it | report the sibling unreadable and plan only this repo's half, naming the other half in Out of scope |

State in one block what the record says: prior art, reverted levers, gates on the area, memory that applies. A plan that contradicts any of it is not written.

## Step 2 — Prove the change, not the landing site

Every `file:line` the plan will cite is grepped now and exists; a reference that cannot be verified is not written. For each site, name the **existing mechanism to reuse** before proposing a new one — a config key, a helper, a naming convention the code already honours — and say so in the child's `**What:**` ("reuse X; do not build a second override"). A second mechanism beside a working one is the failure this step exists to catch, and it is invisible to an executor that never read the code.

Where the edit is known, record the literal `before → after` in the child. Where it is not, record the invariant the edit must keep.

**That the site exists is not that the change is right.** A prescribed value is a claim about code the executor will treat as authoritative, so each one is probed here, read-only, before it is written. Three probes, each with a fallback; the counts they return go in the child's `**What:**` as evidence, not as prose:

| Probe | Run | Fallback |
|---|---|---|
| **Reachable** — the cited site is on the path production actually takes, and everything the change keys on is supplied | Name the trigger and the entry command it invokes (a scheduler's flags, a route, a CLI subcommand), then walk from there to the site. Grep every caller of the function, flag or argument the change branches on, and name the ones that do not pass it and what they do instead | Read the entry point and say which callers you could not enumerate |
| **Unique** — the thing being changed exists once | Grep the literal, pattern or constant being replaced across the tree. Name every copy the child must also edit, or write "1 copy" | Grep the narrowest distinctive substring and say so |
| **Sound on the real corpus** — the prescribed value survives the values the project already holds | Execute the literal against them: a regex or key format against the stored strings the record names, a threshold against the counts the record names. A set the change must enumerate is **derived by reading the registry that holds it**, never listed from memory | State the corpus you could not reach, and make the child's first verification the one that runs the literal against it |

A probe that contradicts the plan changes the plan, here, before anything is written — not the executor's problem later. State each probe's result in one line in the umbrella's `**Context:**`; a decision whose probe was skipped says so in its own reason, so the executor knows which values were proven and which were reasoned.

## Step 3 — Make every decision the executor would otherwise face

List them in the umbrella under **`Decisions made here so the executor does not:`** — numbered, each with its value and a one-line reason: model or API choice, thresholds, budgets and caps, what is refused, lane, size. The test for what belongs here: *would a Sonnet subagent with no transcript have to choose it?* If yes, choose it now.

Two kinds:
- **Yours** — anything the record and the code settle. Decide, write the reason.
- **The user's** — money, product tradeoffs, anything that binds a person. Carry these to the Step 6 gate with a recommended value each; after the answer they are written as decided, in the same block, with `(user)` after the value.

The umbrella states the **executor rule** verbatim, both halves:

- *An executor that finds a decision **missing** reports `blocked — decision missing: <what>` in its handoff and never guesses.* `/pilot` marks such a task failed and it lands in Open, which is where a missing decision belongs.
- *An executor whose own read of the code **contradicts** a decision never implements it as written.* A plan is authoritative about intent and fallible about code, and the executor is the first reader with the file open. **Attended** — implement what the code supports, report `deviated — decision <n>: <what the code showed>` in the handoff, and file an `**Updated:**` line on the child naming the evidence. **Unattended** — report `blocked — decision <n> contradicted: <evidence>` and stop; nobody is present to review a substitute, and a prescribed literal executed on trust is how a plan ships a change its own author would have refused. Same `unattended` property the run already decided once.

**A migration or refactor** — anything where old and new must coexist for a while, in one repo or across several — owes four more decisions, because each was the gap on a real cutover:
1. **Compatibility shape is decision 1**: both work at once (expand → migrate → contract), a flag cutover (new path lands dormant, one switch flips it), or a hard switch — with the fact that forces it (one real platform allowed either auth scheme on a runtime, never both, which ruled out the first). It orders the children: dormant or expand work, then the cutover, then the walk, then the cleanup.
2. **The cutover order**, when the switch is a live sequence across repos or environments: numbered steps, each `<k>. <repo>: /pilot --items <child ids> --prod — proves: <observable>`, the observable a read-only probe of live state, plus the window in between each step and what callers see during it. `.claude/skills/pilot/references/signal.md` is how the steps hand off; the umbrella's stop rule names each repo's reversal.
3. **The last child is the journey walk** — a real user action followed across the changed boundary to where it lands (the stored result, not the accepted request), `**Depends on:**` every other child of the plan, siblings included. `<PREFIX>-pm` closes the umbrella with its last child, so this is what makes "done" mean the journey works. Measured: one side closed its half on proof that the new auth was accepted, while no job had completed for 36 hours.
4. **The cleanup is a held child** — removing the old path waits on a trigger its body states — a soak period after the walk, a caller count reaching zero — so it stays a `waiting` row rather than a memory.

## Step 4 — Emit one umbrella + N children

Match the metadata convention `docs/roadmap.md` already uses — list items, bare, or packed; read a neighbour first and never reformat existing items — exactly as `<PREFIX>-dev` step 1.5 requires. New items go at the top of their section: umbrella first, children in dependency order.

**Umbrella** — `**Id:**` (a stable kebab slug; in the expand form the existing id, never rewritten), `**Category:**`, `**Priority:**`, `**Status:** open`, `**Added:** YYYY-MM-DD HH:MM`, `**Planned by:** <model>, <date>, for execution by /pilot`, `**Milestone:** <n>` when the goal names phases or the roadmap already carries a milestone (the goal's phase number; otherwise the next number after the highest open one), then:
- `**Origin:**` — the ask, quoted, and where it was made
- `**Context:**` — why this shape: what the record said (Step 1) and the mechanisms reused (Step 2)
- `**Decisions made here so the executor does not:**` — Step 3's numbered list, ending with the executor rule
- `**Run:**` — `/pilot --items <this umbrella's id>[,<any existing item riding the mission>] --no-push`, naming which children are parallel-safe; then *this umbrella closes when `<last child id>` closes* — `<PREFIX>-pm` flips it with the last child, never by hand. **The umbrella id, never the child list:** it expands to the children still open in dependency order, so one id survives a resumed or looped run and skips what already closed, where a pasted child list re-offers them
- `**Verification (umbrella):**` — the whole-plan check and the **stop rule**: the measurement that, going the wrong way, halts the plan and files an `**Updated:**` line here. **A stop rule measures the plan's own delta, never accumulated state.** Write it as a before/after over the same corpus, taken by the run that trips it — "how many rows *this plan* changed", not "how many rows differ". A rule written against accumulated state trips on drift that was already there: one real umbrella's stop rule fired on pre-existing coordinate drift, blocked its own last two children, and cost a day until the user amended it to measure the mission's delta. If a delta is genuinely unmeasurable, the stop rule is a **question for the user**, not a threshold the run will trip over
- `**Out of scope:**` — including every reverted lever Step 1 found, by name

**Each child** — `**Id:**` (umbrella-prefixed, `<abbr>-<n>-<slug>`, so a sibling set sorts and reads as one), `**Category:**`, `**Priority:**`, `**Status:** open`, `**Added:**`, then:
- `**Parent:**` the umbrella id · `**Depends on:**` sibling ids, or `nothing` · `**Lane:**` from the registry `.claude/skills/pilot/references/lanes.md` discovers — `pipeline` | `tweak` | any `pilot-lane:` command, by filename · `**Size:**` `small` | `medium` | `large` — how much work: `large` is split into chunks or run tagged `[large]`; it says nothing about the model · `**Complexity:**` `routine` | `hard` — how much judgement: `routine` runs on the agents' own Sonnet, `hard` lifts dev and qa to the session model. `hard` whenever the child's paths intersect `UNATTENDED_DENY` (deploy, auth, project additions) — decided by the path, not by judgement — and otherwise when any of: the probes could not fully ground the acceptance statement; a design decision the plan did not make remains; the change touches auth, payments or a data migration; it crosses modules whose semantics interact; the record shows the lever reverted before. A forty-file rename is `large` + `routine`; a one-line threshold on a drifted cohort is `small` + `hard`
- `**What:**` — WHERE (the verified `file:line`, or the new path) + HOW (the literal `before → after` where known; the mechanism reused) + WHY
- `**Acceptance statement:**` — the end state in the user's terms, where they land, exactly as `/code` Step 0.5 defines it
- `**Verifications:**` — 1–3 as `{assert, type: UX | Integration | E2E}` with **concrete expected values** — counts the record already knows, exit codes, a known-bad input that must be flagged — and the end state among them, mandatory as in `/code` Step 0.5. A verification whose number **feeds a later decision** asserts the discriminator too: which rule produced each count, recorded alongside it. A share that is the union of two rules cannot be split afterwards, and where the evidence is one run nobody can re-take, the field has to exist before the run — the plan is the last place that can require it
- `**Done when:**` — the verifications, plus any record the child must leave (an `**Updated:**` line, a docs sentence)

**The last child walks the outcome.** Every plan ends in one child that walks the umbrella's `**Verification (umbrella):**` the way a user would meet it — `**Lane:** pipeline`, `**Depends on:**` every other child, its acceptance statement the outcome in the user's terms (what the user sees or receives, where they meet it), never that the code exists. `<PREFIX>-qa` walks it like any task, so when the outcome is not there the gap is filed through qa's normal path and the umbrella stays open. On a migration this child is the journey walk Step 3 names. Measured: a run reported done with nothing delivered, because its last code child closed the plan and nothing read the umbrella's own check.

**A goal with phases** — prove it in one environment, then roll it out to the next — gets the current phase in full and each later phase as a **stub umbrella**: no children, `**Milestone:**` the next number, `**Context:**` the phase as the goal states it, `**Run:** /blueprint <stub-id>`, and `**Needs from you:**` every value only the user can give (an identifier or an account only they hold) and every decision the phase will need. The stub is what puts the next phase in the rank from the first day; a report's `Next:` turns to it once the current milestone closes, and asks its needs until they arrive. Measured: a later phase named only in a plan's Out of scope was never filed, and surfaced on day ten when the user asked for it.

**A plan spanning repos** — the umbrella and the walk child live in this repo, the **home**; every other child lives in the roadmap of the repo whose session runs it, with `**Parent:** <home>:<umbrella-id>`, and any `**Depends on:**` across the boundary written `<repo>:<id>`. Each repo's children carry that repo's own abbreviation prefix so a grep finds them on either side. The umbrella's `**Run:**` line gives one command per repo — `in <repo>: /pilot --items <home>:<umbrella-id> --no-push` for the build, then the cutover order's step commands.

**Split rule.** A child is **one lane's task, small enough for one unattended run** — one review unit, at most ~5 files of one change, no mid-task decision. Anything larger splits; anything `/pilot` would tag `[large]` is two children. Stop at `max_items`: if the plan needs more, keep the umbrella and the first `max_items` children and list the remainder in the umbrella's `**Out of scope:**` as `next blueprint: <what they would be>` — or, when the remainder is a later phase of the goal, write it as that phase's stub umbrella — never a child that is secretly three.

## Step 5 — Validate before writing

Against the draft, before any write:
- **Ids** — unique in the file, lowercase kebab as the roadmap's format line requires, every child carrying the umbrella's abbreviation.
- **Dependencies** — every `**Depends on:**` resolves to an id in the file (a sibling, the umbrella, or an existing item), or for `<repo>:<id>` to one in that repo's draft, with no cycle across both; the `**Run:**` order respects them.
- **Landing sites** — re-grep every `file:line` any child cites; one that fails is repaired or removed, never left.
- **Probes** — every prescribed literal, enumerated set and branch argument in the draft carries a Step 2 result, or a stated reason it could not be probed plus the verification that covers it. An unprobed value with neither is the one thing this lane cannot write.
- **Dry-decompose** each child the way `.claude/skills/pilot/references/plan.md` would: derive its lane, acceptance statement and verifications from the child's body alone. A child that derivation cannot read is not written — rewrite it until it is.
- **Decisions** — every choice a child's `**What:**` depends on appears in the umbrella's block; a child that says "pick a threshold" is a child with a missing decision.

Then write the draft to a scratch copy of the roadmap and run `python3 .claude/graph/graph.py build` against it — it warns on a `**Parent:**` or `**Depends on:**` naming an id it cannot find, and on a headless item — and proceed only on a clean build. A `<repo>:<id>` ref resolves against the sibling's roadmap file, which the sibling's draft is not in yet — so on a plan spanning repos, check those ids against the sibling draft by hand here, and run `build` again in every repo after Step 6 writes them, where each must come back clean. No `python3` → check the ids and dependencies by hand and say so.

## Step 6 — Single gate, then write

**Save the draft first** to `.claude/handovers/blueprints/<umbrella-id>.md` (gitignored with its folder): the items, each decision — taken, or awaiting with its recommended value — what Step 2 probed, and `Saved at: <HEAD sha>`. A question that times out then leaves the plan where the next session finds it; any answer deletes the file.

A draft made for a `/pilot` scope stops here: that run asks the decisions in its own sitting and does the write (`.claude/skills/pilot/references/scope.md`). Otherwise one `AskUserQuestion` — the only interaction of the run:

1. **Confirm**:
   - question: "Write this plan? <umbrella title> — <N> items: <numbered list: id · repo when not this one · lane · size · depends on> · Decisions taken: <the numbered block, one line each> · Probed: <what Step 2 ran against the code and what it changed, or none> · Prior art: <id or none> · Reverted levers refused: <names or none>"
   - header: "Confirm"
   - options:
     - label: "Write and run (Recommended)" — description: "Append the umbrella and children to docs/roadmap.md, commit, then start the umbrella's Run line"
     - label: "Write it" — description: "Append and commit; start the run yourself later"
     - label: "No, cancel" — description: "Stop here; nothing is written"
   - The automatic "Other" reorders, drops, adds or resizes items and amends decisions — incorporate, re-run Step 5, and re-ask the full gate once.
2. **Decide** (only when Step 3 carried user-owned decisions):
   - question: "These are yours: <numbered rows — decision · recommended value · why>"
   - header: "Decide"
   - options:
     - label: "Take the recommended values (Recommended)" — description: "Write them as decided, marked (user)"
     - label: "None — cancel the plan" — description: "Nothing is written"
   - The automatic "Other" overrides per row.

Timeout → the Gate policy above.

**On confirm:** write `docs/roadmap.md` with the decisions as answered, `git add docs/roadmap.md`, commit as `roadmap: blueprint <umbrella-id> — <N> items`, run `python3 .claude/graph/graph.py build`, and confirm `roadmap-open` lists the umbrella with its children nested. No push: the commit rides with the next lane's close-out, and every lane's Step 0 reports it as held until then. A plan spanning repos commits each sibling's roadmap the same way in that repo (`git -C ../<repo> add docs/roadmap.md`, same message, never pushed), runs `python3 .claude/graph/graph.py build` in each repo — clean in all of them, or the dangling ref is fixed before anything is signalled — then signals each sibling session per `.claude/skills/pilot/references/signal.md`.

**On "Write and run":** after the commit and the clean build, use the `pilot` skill with the umbrella's `**Run:**` arguments — `--items <umbrella-id>` and its flags — so the run starts with no further question; typed ids are its Confirm. Measured: confirm the plan → compact → type `/pilot` → confirm again cost the user three to four turns per plan, each one hours apart on a phone. A stub umbrella has nothing to run: write it and stop.

## Done

Report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged) and closing line, the same closed status words, the same writing rules.

**This run's rows.**

- **Verdict** — written and committed, or parked on the decisions it names.
- **Learned** — what the record and the code changed about the ask: prior art that already covers part of it, a lever the log shows reverted, a landing site that did not exist, a prescribed value the corpus refused. Usually the reason this lane was worth running.
- **Status** — the record read (`done`, with the prior-art id or "none"), landing sites (`proven`, N refs grepped), prescribed values (`proven`, N probed / M reasoned — the reasoned ones named), items written (`done`, umbrella + N), the commit (`done`, sha), the graph build (`done`, or `not done — no python3`), the model this session ran on.
- **Open** — one row for the plan, unless "Write and run" already launched it: it needs a person to launch it. `Next` is the umbrella's `**Run:**` line verbatim — `/pilot --items <umbrella-id> --no-push`; the why cell names the alternative for a run someone wants to sit in on, `/code <first child id>`. A plan spanning repos adds one row per sibling: `Status` when the signal reached its session, else Open with `Next: in <repo>: /pilot --items <home>:<umbrella-id> --no-push`. A gate this run parked outranks it.
- **Emerged** — `None` as a rule: the items are what was asked for, so they are Status rows, not scope that appeared.
- The closing line derives from Open as `.claude/skills/code/references/close-out.md` states — normally the `/pilot --items … --no-push` line, which is the whole point of the run.
```

---

## § /tweak — skills/tweak/SKILL.md

```markdown
---
name: tweak
description: Sanctioned lightweight lane for iterative work — pixel nudges, copy rounds, small hotfixes — at the top level, without the full pipeline. Close-out is batched and enforced at push time.
---

# Iterate

**Usage:** `/tweak <description>` — small, iterative, inline-verified changes. For features and bug fixes that need review depth, use `/code` / `/fix`.

**Examples:**
- `/tweak nudge the map labels so city names don't overlap`
- `/tweak reword the pricing card subtitles`

## Lane rules

- Work happens at the top level — no dev/qa/pm subagents. Skill governance still applies: load the owning domain skill before editing (skill-guard enforces this).
- **Verify inline after every change:** visual change → screenshot via agent-browser and show it; backend change → curl/command with the observed output shown. No unverified iteration rounds.
- Commit in small named steps. Do **not** write a delivery-log entry per commit — close-out is batched at exit.
- **Scope guard:** if the work grows into schema/API changes, auth, migrations, or anything needing review depth, stop and route it through `/code` or `/fix` instead.

## Exit — batched close-out (mandatory)

Run when the user says done, or asks to push or deploy. (The `close-out-gate` hook blocks push and deploy until a delivery-log entry covers the burst — iterate freely, but nothing leaves the machine without this.)

1. **Review the burst** — use the `<PREFIX>-review` skill on the accumulated diff since the last delivery-log entry. Fix non-source nits directly; a source finding that needs real review depth → route to `/fix`.
1.5. **Walk the end state, once** — name the journey this burst was for and trace it end to end against the running stack, with shown evidence. Each tweak was verified inline where it landed; none of them proves the journey still arrives, and a burst of individually-correct nudges is exactly how a path breaks between its steps. If it does not arrive, that is a `/fix`, not a close-out note. (No `custom-tests.yaml` entry is captured here — this lane persists nothing; the walk is evidence in the log entry.)
2. **Log** — one `<PREFIX>-log` entry covering the whole burst (name the commits it spans).
3. **Docs + references** — use `<PREFIX>-docs` to check staleness; use `<PREFIX>-skill` for reference sync scoped to the affected skills.
3.5. **Stop the servers this burst started** — as `/code` Step 3 stops its verification stack, with the same exception.
4. **Push + scorecard** — same close-out as `/code` Step 5: push policy via the `<PREFIX>-deploy` skill § Push policy (a push that fires prod CI is an irreversible gate — ask, park on timeout; a security hold is reported, not pushed, as there), then the verified scorecard (committed / pushed / security / logged / docs / ref-sync, each evidence-checked).
5. **Report** — per `.claude/skills/code/references/close-out.md`: the same five blocks (Verdict · Learned · Status · Open · Emerged), the closing line, the same closed status words. The burst is one Status row per tweak plus the close-out rows; the end-state walk from step 1.5 is the row that carries `proven` or `not proven` for the journey as a whole. This lane runs no `<PREFIX>-dev`, so scope the burst uncovered has no writer but this one — file it per `.claude/skills/code/references/close-out.md` block 4 and cite the id, or leave it Open with the command that picks it up.
```

---

## § /audit — skills/audit/SKILL.md

```markdown
---
name: audit
description: Assess the project's security backlog — dependency advisories and the findings every security slot left in its baseline — give each one a VEX status, file only the exploitable ones, and never re-decide a settled one.
pilot-lane:
  routing: A task that assesses dependency advisories — evidence gathering against the audit tool and the repo, never code work. Fixing an advisory is a `pipeline` task, not this lane. A task invokes it as `/audit --max-packages 5`, so one mission task never spends a window on a large backlog.
  close-out: 'vex.yaml statements + a roadmap item per `affected` one'
  spend: none
  apply: >-
    Re-run the audit read-only and abort on any drift from the id set the statuses were decided
    against. Write every candidate to `<PREFIX>-review/references/vex.yaml` — the assessed ones with
    their status, the rest `under_investigation` — then file every `affected`
    one as a roadmap item carrying its path and action, and commit both together. Preflight
    (non-mutating): the audit command exits, `vex.yaml` parses, `docs/roadmap.md` is writable.
  reversal: statements and roadmap items land in one commit — `git revert <sha>` replays it.
whats-up-store:
  reads: python3 .claude/skills/<PREFIX>-review/scripts/watch.py open --json — the one count of open security work over what the latest whole-tree check still finds (unjudged, unfiled, filed, left with no upstream fix, the other slots' backlog above low, the check's age), so an advisory an upgrade removed never counts
  healthy: all of — the check ran within 72 hours (one nobody refreshed reports zero exactly like a clean tree), zero unjudged, zero unfiled, zero backlog above low. `filed` and `left` are shown, never unhealthy. A critical makes the row high and first. Unjudged, unfiled or backlog → the row's `Next` is `/audit`, which a run takes on its own
  when-bad: degraded
---

# Audit

**Usage:** `/audit` — assess every advisory and backlog finding this project has not assessed, in one run. `/audit --max-packages N` — stop after N packages.

An advisory count is not risk. This lane turns the dependency slot's output, and the backlog the other security slots left in `scan-baseline.txt`, into one VEX status per finding and files only what is exploitable here. The triage rule, the five justifications and the compensating-control rule live in `<PREFIX>-review/references/security-review.md § Triage` — **read it and do not restate it**; this file is the driver, not a second copy of the rule.

## Step 0 — What is already decided

**Flag parse (first):** `--max-packages N` bounds Step 1 to the top N packages. Anything else in `$ARGUMENTS` filters the candidate set to advisory ids or package names matching it case-insensitively; nothing matching → say so and assess the unfiltered set, because a typo'd filter must never read as "nothing to assess".

1. Read `<PREFIX>-review/references/vex.yaml`. Absent → this is the first run; create it.
2. Refresh the advisory watch: `python3 .claude/skills/<PREFIX>-review/scripts/watch.py refresh` — it runs the `<PREFIX>-review/references/scanners.yaml` entry with `slot: dependencies` on the whole tree and writes `.claude/scans/watch.json`, whose `findings` (each with its fixed version) are this run's dependency candidates. That entry is empty (no tool installed) → say so as the reason the tree is unassessed and stop; picking or installing a tool is install's and upgrade's job, never this run's. **The command reads what ships, not only what the manifests ask for.** A component that ships as a built image installs packages its manifest never names — the base image's own, and resolved versions of the rest — so for it the entry scans the image (`osv-scanner scan image`, `trivy image`, `grype` — recognition aids) or a package list its build writes; a manifest scan stays right for a component that ships none. An entry that misses an image is filed as a roadmap item and run as it stands — rewriting it mid-run would change the set the batches were counted against. A tool that errors rather than reports — a non-zero exit with no findings, a network failure — → record that in `vex.yaml` as the reason the tree is unassessed, file the fix as a roadmap item, and stop; do not report the tree clean, and do not stand in for the tool by hand — a substitute nobody recorded is re-improvised by every run, and once the fix lands the next run loses nothing, since every answer is kept.
3. **Diff the id sets.** A candidate is an id the file does not carry, or one whose `package` version has moved. Everything else is carried forward untouched — its status was decided against the version still installed, and re-deciding it is the cost this lane exists to avoid.
4. **Record every candidate before deciding any of them** — one `under_investigation` statement each, carrying only `id`, `package`, `commit` and `first_seen`. No tracing, no judgement; this is bookkeeping and it is cheap. A candidate that is never written is invisible to `open-advisories`, so a run that assesses ten of a hundred leaves the store answering `(none)` and `/whats-up` reading the tree as clean. "The rest keep `under_investigation`" is only true once the rest are on the file.
5. **The other slots' backlog.** `python3 .claude/skills/<PREFIX>-review/scripts/scan.py backlog` lists every `scan-baseline.txt` finding above low that no statement decides yet — the findings that existed before the slots ran. They are candidates too, grouped by file; a low one is decided only when its file is taken anyway. Deciding one writes its statement under the key the line carries, which takes it off the backlog.
6. Report the split before working: `<N> carried · <M> to assess, in <P> packages and <F> files`.

## Step 1 — Assess every package and file, 5 at a time

Rank the **packages** (dependency advisories) and **files** (every other slot's backlog) per `security-review.md § Triage` and work them from the top in batches of 5 until none is left, or until `--max-packages` is reached. The unit is the package because the batch is, and advisory count is an input to neither. A person who types `/audit` wants the backlog decided; making them re-run it once per five packages turns one decision into a chore they stop doing.

Then assess **every** advisory in each package taken. They share the sink and usually the same fix, so a package is one act of tracing and its advisories cost a line each. Bounding the rows instead of the packages spends a whole run inside one noisy dependency and never reaches the rest of the route — thirteen near-identical decoder advisories, one version bump, and the multipart parser that reads the same upload bytes one hop earlier left undecided. Put fewer than 5 in a batch when a package turns out to carry a large set; the bound is the size of the batch, not the number.

**Close each batch before starting the next**: write its statements and run Step 2 for it, so a run that dies loses one batch and never the ones already decided. Then run `bash ~/.claude/usage-snapshot.sh --read` and start the next batch only while `left > cost`, `cost` being the rise across the batch just finished — the rule `/pilot` Step 2 states, cited not restated; an `unknown` reading decides nothing and the run proceeds.

**The floor applies when the run is bounded.** § Triage's severity floor is what admits a critical whose package ranked below the cut — under `--max-packages`, or when the allowance stopped the run, the cut is the only thing it exists to override. It needs a scanner that emits severity: none in the output → enrich from the OSV API, and if it stays unavailable say so in the report rather than reporting the floor clear.

Everything not reached keeps the `under_investigation` statement Step 0 wrote, which is what makes the store say the work is unfinished rather than silently dropping it.

`/pilot` dispatches this lane with `--max-packages 5` (its `routing:` says so): one mission task stays one bounded piece of work, so an unattended run can take it without a grant (`spend: none`), and the standing mission reaches the rest on later tasks.

For each, follow `security-review.md § Triage` and write the statement. `affected` needs the path and an action; `not_affected` needs one of the five justifications; a control that can be turned off is a `compensating_control` on an `affected` statement, never a justification.

## Step 2 — File what is exploitable

Each `affected` statement, and each upgrade `security-review.md § Triage` sends a package to, gets a `docs/roadmap.md` item in the format `<PREFIX>-dev` step 1.5 uses, carrying its path and action, and its `**Id:**` goes back into the statement's `addressed:`. An item carries what `/pilot` needs to run it untouched: `**Lane:** pipeline`, `**Complexity:**` (`routine` for an upgrade within the major version, `hard` for a major one), `**Priority:** critical` when any advisory it closes is critical, and for an upgrade `**Upgrade:** <package> <from> → <to>` per package plus the manifest it pins in. Lower the item's priority one step when a verified `compensating_control` covers the path — the control reduces risk without removing the vulnerability, which is a priority input and never a status.

Commit the batch's statements and items together, then reproject: `python3 .claude/graph/graph.py build`.

## Done

Report per `.claude/skills/code/references/close-out.md` — the five blocks, the closing line, the same closed status words. `<N> assessed` is a Status row. Anything still unassessed — `--max-packages` or the allowance stopped the run — is an Open row with `Next: /audit`, **naming the packages it sits in** and what stopped the run, since a bare count tells the next run nothing about what it is ranking. Each `affected` one filed is an Emerged row naming its roadmap id, and the closing line carries its fix command; an `affected` one you could not trace to a sink stays Open, because nobody else will pick it up.

This lane runs no `<PREFIX>-dev`, so scope it uncovers has no writer but this one — file it per `.claude/skills/code/references/close-out.md` block 4 and cite the id.

In a cloud session, push after each batch and end in a pull request, per `<PREFIX>-deploy` § Cloud session: a commit left on that machine is lost with it.
```

---

## § /revert — skills/revert/SKILL.md

```markdown
---
name: revert
description: Sanctioned rollback — git revert (never reset), scoped re-verification via <PREFIX>-test, and a logged reversal.
---

# Revert

**Usage:** `/revert <commit-ish or description of what to undo>`

## Step 0 — Confirm scope

Identify the commits to undo from `git log --oneline` and the delivery log. Present the exact commit list via AskUserQuestion before touching anything. **Never `git reset` shared history** — `git revert` preserves the audit trail (a reset once destroyed a delivery-log commit alongside the target).

## Step 1 — Revert

`git revert` the confirmed commits (newest first). Resolve conflicts; keep revert commits separate from any new work.

## Step 2 — Re-verify

Use the `<PREFIX>-test` skill: Smoke + every `custom-tests.yaml` verification whose `paths` intersect the reverted files. A failure here means the revert is incomplete — fix before proceeding. Retire or amend any captured verification that asserted the now-reverted behavior.

## Step 3 — Log the reversal

Use `<PREFIX>-log`: one entry naming what was reverted and why. Flip any roadmap item the reverted work had closed back to `open`.

## Step 4 — Close out

Push + verified scorecard, same as `/code` Step 5. If the original change was deployed, redeploy the reverted state to the same envs via `<PREFIX>-deploy` (prod requires § Before ship first, as `/code` Step 4 does, and its gate — park on timeout). Then report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged), the closing line and the same status words, with a Status row for the re-verification: a reverted state nobody re-checked is `not proven`. What the revert re-opened belongs in Emerged, and Step 3's flip back to `open` is what earns it that block — the row cites the roadmap id.
```

---

## § /tidy — skills/tidy/SKILL.md

```markdown
---
name: tidy
description: Resolve leftover WIP — sweep the dirty working tree, stashes, worktrees and stale branches, investigate history to establish what each item actually is, then route every item to commit / deliver / discard / ignore.
---

# Tidy

**Usage:** `/tidy` — sweeps the whole repo. `/tidy <paths or area>` limits the sweep.

**Examples:**
- `/tidy`
- `/tidy <path prefix>`

## Gate policy

`commit`, `deliver`, `ignore`, `keep` are reversible — on timeout proceed with the proposal and label it `auto-selected on timeout — not user-confirmed`. `discard` destroys uncommitted work and is **irreversible** — park on timeout, never discard on silence.

## Step 1 — Sweep

One read-only pass: `git status --porcelain`, `git rev-list --count @{upstream}..HEAD` (report "no upstream" rather than failing when the branch has none), `git stash list`, `git worktree list`, and per local branch its merged-into-default state, unique-commit count (`git rev-list --count <default>..<branch>`), and last-commit date. Add recent CI status if `gh` is available. Scope to `$ARGUMENTS` when given.

If the tree is clean with no stashes, extra worktrees, or stale branches, report that and stop — nothing to tidy.

## Step 2 — Establish intent (history investigation)

Never call an item accidental, orphaned, or stale from its appearance alone — **a `discard` or `ignore` disposition requires a history probe backing it.** Probe only what the sweep leaves ambiguous:

| Ambiguity | Probe |
|---|---|
| Deleted or removed content | `git log -S"<distinctive token>" -- <path>` plus a repo-wide grep for surviving references — content whose replacement already landed is **superseded on purpose**, not an accident |
| Untracked file | `git log --diff-filter=D -- <path>` (was it deleted before?) and whether an existing `.gitignore` rule was meant to cover it |
| Modified file | `git log -1 --format='%h %s' -- <path>` — an unfinished follow-up to that commit, or unrelated drift? |
| Stash | `git stash show -p` against the current tree — already landed, or still unique? |
| Branch | merged with 0 unique commits → leftover pointer; unmerged commits → real WIP, treat it as an item |

State the evidence behind each conclusion. When a probe contradicts your first read, say so plainly and go with the probe.

## Step 3 — Propose dispositions

Present one table — item · what it is · evidence · disposition — using this fixed vocabulary:

- **commit** — finished work → group into named commits by concern
- **deliver** — unfinished real work → route to `/code`, `/fix`, or `/tweak`; do not commit it here
- **discard** — scratch, superseded, or generated output
- **ignore** — local-only or generated → a `.gitignore` rule instead
- **keep** — deliberately uncommitted; say why and leave it alone

Then one AskUserQuestion: "Apply this plan?" — options: `Apply as proposed` · `Apply, but keep everything marked discard` · `Stash it all instead` (one named stash, decide later) · `Cancel`.

## Step 4 — Apply

In this order, so nothing is destroyed before it is recoverable:

1. **commit** — one commit per concern. Load the owning domain skill before any edit (skill-guard enforces this).
2. **ignore** — add the `.gitignore` rules, `git rm --cached` anything already tracked, commit that.
3. **discard** — `git stash push -u -m "tidy-discard-<YYYY-MM-DD>" -- <paths>`, never `checkout --` or `rm`. Same clean tree, but recoverable; tell the user the stash name and leave dropping it to them.
4. **branches** — `git branch -d` only, never `-D`: `-d` refuses anything unmerged, so it is self-protecting. Report the printed SHAs as reflog-recoverable.

## Step 5 — Close out

- Anything committed → one `<PREFIX>-log` entry covering the tidy, then push per `<PREFIX>-deploy` § Push policy (a push that fires prod CI is an irreversible gate — ask, park on timeout; a security hold is reported with its roadmap ids, not pushed).
- Anything `deliver` → name each one and the command it goes to; hand them over rather than starting them silently.
- Nothing committed → no log entry, no push.

## Done

Report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged) and closing line, the same closed status words, the same writing rules.

**This run's rows.** Re-run the Step 1 sweep and make it the Status block — working tree, unpushed commits, stashes, worktrees, branches, CI — each row an observed fact, never a claim about what was applied. Every item you touched gets a row carrying its disposition. `deliver` and `keep` items are still dirty **by design**: they are Open rows naming the command they go to, so "clean" is never overstated. A `tidy-discard-*` stash is an **Emerged** row — it is named, and this command's own Step 1 sweep is what surfaces it again. Work you found that belongs to someone else's backlog is an Emerged row too, filed per `.claude/skills/code/references/close-out.md` block 4 and cited by id — this lane has no `<PREFIX>-dev` to file it for you.
```

---

## § /wrap — skills/wrap/SKILL.md

```markdown
---
name: wrap
description: Manually trigger post-change close-out — <PREFIX>-log + <PREFIX>-docs + <PREFIX>-skill reference sync. Use when work happened outside the /code or /fix pipelines.
---

# /wrap

Close-out for changes made **outside** the normal `/code`/`/fix` pipeline — ad-hoc edits, direct data fixes, manual config changes, or any work where `<PREFIX>-pm` didn't run automatically. The `/code` and `/fix` pipelines run `<PREFIX>-pm` at the end; use `/wrap` only when they didn't.

**Usage:** `/wrap <description of what changed>` — append `--no-push` to skip the close-out push

**Examples:**
- `/wrap manually updated database row to fix corrupted state`
- `/wrap changed configuration value in cloud console`
- `/wrap ad-hoc script run that imported new dataset`

## Step 0 — Review (conditional)

If commits since the last delivery-log entry touch governed source paths (check `governed-paths.conf` `GOVERNED_ROOTS` against `git diff --name-only`), use the `<PREFIX>-review` skill on that diff first — ad-hoc source changes otherwise ship on self-review only. Fix non-source nits directly; a source finding needing depth → route to `/fix`. Skip this step when only docs/config/data changed.

## Step 1 — Delivery log

Use `<PREFIX>-log` skill to append a log entry to `docs/project-log.md` for the most recent commit. Pass `$ARGUMENTS` as context for the entry title and body.

## Step 2 — Docs sync

Use `<PREFIX>-docs` skill to check whether project docs need updating based on what changed. Update any that are stale. Pass `$ARGUMENTS` as context.

## Step 3 — Reference sync

Use `<PREFIX>-skill` skill to run the reference sync check:
- Verify `governed-paths.conf` matches current directory structure
- Confirm `## References` and `## Reference Sync` parity per the `<PREFIX>-skill` parity invariant (static-content skills exempt, or scoped to their project-authored references)
- Confirm `skill-manifest.md` is current

Scope to affected skills only — do not run a full manifest audit unless something actually changed.

## Step 4 — Push + scorecard

Skip if `--no-push` was passed or no remote is configured. Resolve pushability via the `<PREFIX>-deploy` skill § Push policy: a push that fires a prod CI deploy is an irreversible gate (ask via AskUserQuestion; park on timeout — never push on silence); otherwise push now. A `push: held — security review` result is not pushed (`<PREFIX>-review` § Before ship): a Status row names the held items' roadmap ids, or the slot that errored. Then verify against reality — never claims: committed (`git log --oneline -3`), pushed (`git rev-list --count @{upstream}..HEAD` → 0, or "not pushed — <reason>"), security (the `scan.py status --one-line` summary), logged (entry at top of `docs/project-log.md`).

## Done

Report per `.claude/skills/code/references/close-out.md` — the same five blocks (Verdict · Learned · Status · Open · Emerged) and closing line, the same closed status words, the same writing rules. This is the shortest lane, so most runs are a one-line Verdict, a five-row Status, two `None`s, and a closing line saying it is safe to start fresh.

**This run's rows.** Status: the change being wrapped, the delivery-log entry, docs, reference sync, and the push — the last three from the Step 4 checks, each verified against reality. The change itself is `done`, not `proven`, unless something actually exercised it — ad-hoc work usually has nothing that did, and saying so is the point of wrapping it. Open: a source finding from Step 0 with `Next: /fix <it>`, anything left unpushed and why, docs left stale. This lane runs no `<PREFIX>-dev`, so **scope it uncovered has no writer but this one** — file it as a roadmap item per `.claude/skills/code/references/close-out.md` block 4 and make it an Emerged row citing the id, or leave it Open with the command that would pick it up. Naming it in prose alone is how ad-hoc scope disappears. Do not describe what `<PREFIX>-log`, `<PREFIX>-docs` or `<PREFIX>-skill` did — the log entry is that record.
```
