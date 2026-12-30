# Lifecycle Skill Templates

Substitute `<PROJECT>` with the project name and `<PREFIX>` with the chosen prefix.

These skills are project-agnostic and require minimal substitution.

---

## § tosk-log/SKILL.md

```markdown
---
name: <PREFIX>-log
description: Use after every completed task in <PROJECT> — always the final step, after all other skill checklists are done — to append a delivery log entry to docs/project-log.md. Trigger whenever finishing any implementation work, bug fix, refactor, or infrastructure change. Records what shipped, how it was tested, and which skills were used.
---

# <PREFIX>-log

Project delivery log for <PROJECT>. Appends one entry to `docs/project-log.md` after each completed task so there's a running record of what shipped, how it was verified, and which skills drove it. Always the **last** step — run this after all other skill update checklists are done.

## Owned Paths
- `docs/project-log.md`  ← explicit file override; `docs/` directory is otherwise owned by <PREFIX>-docs

## Process

1. Identify the **primary feature/fix commit** for the task — the commit that changed source paths, never workflow bookkeeping (`test:`, `log:`, `docs:`, `chore(deploy-config):` commits). If the invocation prompt names a `Feature commit:` hash, use it; otherwise pick it from `git log --oneline -8`
2. Run `git log <hash> -1 --format="%ai"` to get that commit's timestamp — extract the `HH:MM` in local time for the date field
3. Identify which skills were actually invoked, from the session markers `skill-mark.sh` writes — the only source that sees skills loaded **inside the `<PREFIX>-dev` / `<PREFIX>-qa` subagents**. Scope by **session**, anchored on this agent's own marker (`skill-mark.sh` appended `<PREFIX>-log` to it as this skill loaded, so its last line identifies it):
   ```bash
   NEWEST=$(for f in $(ls -t /tmp/<PREFIX>-skills-* 2>/dev/null); do
              [ "$(tail -1 "$f" 2>/dev/null)" = "<PREFIX>-log" ] && { echo "$f"; break; }; done)
   [ -n "$NEWEST" ] || NEWEST=$(ls -t /tmp/<PREFIX>-skills-* 2>/dev/null | head -1)
   SESSION=$(basename "$NEWEST" | sed -E 's/^.*-skills-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}).*/\1/')
   cat /tmp/<PREFIX>-skills-"${SESSION}"* 2>/dev/null | sort -u | grep -E '^<PREFIX>-'
   ```
   **Scope by session, never by file mtime.** Marker filenames carry the prefix but not the project, so two sibling projects sharing a `<PREFIX>` (e.g. a `-agent` and a `-web` repo under one product name) write into the same `/tmp/<PREFIX>-skills-*` namespace. An mtime window pulls the sibling's skills into this project's entry; a session id cannot.
   Use that list for the **Skills** field, joined with ` · `. The `grep -E '^<PREFIX>-'` filter is required — markers also record slash-command names (`code`, `fix`, `revert`), which are not skills.

   **A marker is evidence a skill ran; it is never evidence a command did — or didn't.** `skill-mark.sh` fires on the Skill tool, so it catches what the model invokes; a command the *user* types is not always routed that way and may leave no trace. Observed: a `/pilot` mission whose marker recorded the lane it dispatched but not `pilot` itself. Never conclude from a marker that a command did not run, and never reconstruct a run's shape from marker contents — for that, read the delivery log (`**Decisions:**` records the gates a command actually asked) and `git log`. This filter drops command names anyway, so the **Skills** field is unaffected; the warning is for anyone reaching for markers as a general audit trail.

   **Do not scan the session transcript for this.** The old approach (`grep '"skill":"…"'` over `~/.claude/projects/*.jsonl`) reads only the *parent* session, which structurally cannot see subagent skill loads — measured at 27–64% recall for `<PREFIX>-review`, a skill `<PREFIX>-qa` runs on every single task. It is also blocked outright on machines with a secret guard over `~/.claude/`. If you ever fall back to it, mark the field as best-effort in the entry.

   If the marker list comes back empty (markers are in `/tmp` and do not survive a reboot), use `—`. Do not reconstruct the list from memory — an invented list is worse than an honest `—`.

   One session writes exactly **one** marker — subagents inherit the parent's `transcript_path`, so there is nothing per-agent to merge; the glob is a `*` only so markers written by an older, doubled-suffix install still match.

   Two accepted limits: a session that ran several tasks accumulates skills across all of them in that one marker, so a second task in one session can over-report slightly; and agents (`<PREFIX>-dev`/`-qa`/`-pm`) never appear, because they are not skills — and in a pipeline run they always ran anyway, so their presence carries no information.
4. Write the new entry at the **top** of `docs/project-log.md`, immediately below the header block, before the previous `---` separator
   Then run `python3 .claude/graph/graph.py check-decisions` and fix every term it names before committing — it reads the new entry's `**Decisions:**` line back through the parser the store uses, so a gate the store would silently drop is caught while the entry can still be edited. It checks only the newest entry: older ones are append-only history. If the script is absent or exits 2, note it in the handoff and continue.
5. Commit the log entry — stage `docs/project-log.md` only and commit:
   ```bash
   git add docs/project-log.md
   git commit -m "log: <short title from the entry>"
   ```
6. Reproject the delivery graph so this entry becomes queryable — the log is the projector's
   primary input, so an unprojected entry is invisible to every downstream query:
   ```bash
   python3 .claude/graph/graph.py build
   ```
   The index is gitignored, so nothing further to commit. If the script is absent or exits
   non-zero, note it in the handoff and continue — this step never blocks the close-out.

## Entry Format

~~~
---
### YYYY-MM-DD HH:MM · `<7-char hash>` — <short title (not the commit message verbatim)>

<1–3 sentences. What shipped and why it matters. No label — this is the body.>

**Tests:** <what was actually verified>
**Skills:** <PREFIX>-x · <PREFIX>-y
**Security:** <the `scan.py status --one-line` summary: slots ran, empty, errored · new findings decided, held> (omit line entirely if no security slot ran for this change)
**Deployed:** <component> → <env> · <url> (omit line entirely if no deploy happened)
**Addresses:** <roadmap **Id:** value(s), comma-separated> (omit line entirely if no tracked item is addressed)
**UAT-deferred:** <verification names — why each could not run, + how confirmed> (omit line entirely if nothing was deferred)
**Decisions:** <gate>=<value> (<user|timeout|agent|pilot-auto>) · … (omit line entirely if no gate was answered)
**Checklist:** <skill> — <what changed> (omit line entirely if nothing to note)
~~~

**Field guidance:**

- **Title** — short, plain English. Not the raw commit message — rephrase for a human skimming the log.
- **Body** — 1–3 sentences. Add context beyond the title: *why* it was needed, *what problem* it solves, any non-obvious decisions.
- **Tests** — be honest. "manual smoke" is a real test. Common values: `lint + type check (clean)`, `manual smoke in browser`, `E2E: <scenario>`, `none`. If a gate decision was auto-selected on a timeout, say so here — never record it as user-confirmed. Same for a scope the pipeline derived rather than asked: when QA's handoff reports `regression=<value> (derived: <reason>)`, carry that reason here, so the log says *why* the run was as broad as it was. When QA's handoff reports `Fanned out: N children (…)`, append `· fanned out: N` here as well — it is the only durable record of how many verification children a task cost, and the field set is closed, so it rides on this line rather than getting one of its own. Carry its `priors: N walked of M selected (cap C)` verbatim too when it has one — three numbers, no rewriting: that triple is the only durable record of how wide a regression actually went, and it is what lets a later reader see a cap being exceeded run after run rather than once.
- **Skills** — only skills confirmed present in the marker union from Process step 3, separated by ` · `. Use `—` if none found; never reconstruct from memory. This field is the source of the delivery graph's `USED` edges, and it is the **only** record that a no-file-trace skill like `<PREFIX>-review` or `<PREFIX>-debug` ran — git cannot recover it, so an inaccurate list here is unrecoverable later.
- **Deployed** — one line per component deployed this session, taken verbatim from the deploy-owning skill's report (e.g. `backend → test · https://test-api.example.com`). Omit the line entirely when no deploy happened.
- **Addresses** — the `**Id:**` of each `docs/roadmap.md` item this task advances or closes, comma-separated (e.g. `verification-email-on-signup, stripe-receipt-sender`). This is the durable roadmap↔delivery link: without it the connection survives only as a status flip that nothing can trace back. Use the ids the pm step confirmed; omit the line when the task addresses no tracked item, and say so in the pm handoff rather than guessing an id.
- **UAT-deferred** — verifications QA could not run in any environment, carried from the pipeline. **Each name is followed by a spaced dash and the reason it could not run** (e.g. `` `login-flow-e2e` — no non-prod env for this component (user-confirmed) ``). The reason is not optional prose: it is the only thing that tells a later `open-deferrals` read whether the entry is structurally unprovable or something a person could still close, and the routing that decides that already happened when the deferral was accepted. Without it the entry is permanently unclassifiable — the text is never recoverable later. Backtick each verification name so it stays machine-readable. These are open follow-ups; omit the line when none.
- **Decisions** — one term per gate that came up this task, as `<gate>=<value> (<how>)`, joined by ` · ` — e.g. `regression=full (agent) · ship=hold (timeout) · defer=accept (user)`. `<how>` is `user` (a real answer), `timeout` (a default taken on silence), `agent` (derived by the pipeline from evidence rather than asked — the regression scope resolved from the changed paths is the standing case), or `pilot-auto` (decided autonomously mid-mission). **`<how>` is exactly one of those four words** — the measurement or reasoning behind an autonomous conclusion goes in the entry's prose, never inside the parentheses: `open-gates` reads the text after a spaced dash there as the gate's `condition`, and the checklist compares the word, so `(measured — …)` is a gate nobody can classify. A gate that was deliberately **not** decided is recorded as `<gate>=parked (human-gated — <what would answer it>)` — an autonomous lane may produce the evidence for a keep/ship verdict but never the verdict itself. **Say what would answer it, after a spaced dash.** That clause is the only record of whether the gate waits on a person or on evidence that has not arrived yet, it is what `open-gates` returns as the gate's `condition`, and it is the same thing a verification's `last.reason` carries — a gate parked with the bare word is a question nobody can classify, so it comes back as an open decision every time anyone looks. When a later run re-measures the claim and the answer needs no irreversible action, record the conclusion the same way under the same name: `<gate>=superseded|expired|moot (pilot-auto)`, with the measurement that decided it in the entry's prose. **An unanswered gate is never recorded as decided, and a timeout or auto-decision is never recorded as `user`** — this line is the only durable record of whether a shipped change was actually consented to. Omit the line when no gate came up.
  **A gate name is stable for the life of the decision, and specific enough to be answered by name.** `graph.py open-gates` keys every decision by the gate name, so the entry that *answers* a parked gate closes it only by repeating that name **verbatim** — and any newer decision on that name closes *every* earlier parking of it. A name a lane reuses on every run therefore describes several different verdicts at once: one real lane parked `keep/adopt` four times over four separate experiments, and answering any one of them would have closed all four. Name the decision, not the step that raised it. **Keep the value a plain word too** — `=**KEEP**` reads as a different answer than `KEEP` to anything comparing it, and one such entry left its gate reading `parked` for a fortnight after it had been answered twice. A new name is a new gate and the old one stays parked forever — and the error is directional: a stale `parked` reads as work outstanding, so the close-out over-reports unfinished business, which is the one failure the query exists to prevent. Answering a gate needs no special step: record `<gate>=<value> (<how>)` in the entry that resolves it, under the name it was parked as. Editing an old entry in place is **migration only** — for gates parked before this rule existed, whose answer was never recorded under any name.
- **Checklist** — one `skill — note` per skill whose reference files were updated. Omit the line entirely if nothing was updated.

**The field set above is closed — do not invent new fields.** The delivery graph projects known fields and silently ignores unknown ones, so an invented field looks fine and contributes nothing. Work that is *left over* rather than *done* already has two homes: scope someone will pick up later belongs in `docs/roadmap.md` as its own item (the body sentence may name it), and a verification that could not be run belongs in `**UAT-deferred:**`. A field like `Follow-ups:` restating a roadmap item it already created is duplication, not a record. If a genuinely new field is needed, it must be added to this template, the `docs/workflow.md` template, and the upgrade checklist in the same change.

## Quality Checklist
Required steps before writing the log entry:
1. [ ] Entry is at the top of docs/project-log.md (below the `# Project Log` header)
2. [ ] Hash is the primary feature/fix commit — not a `test:`/`log:`/`docs:` bookkeeping commit — and HH:MM comes from that commit's timestamp
3. [ ] Skills field is derived from the `/tmp/<PREFIX>-skills-*` marker union (Process step 3), not from the session transcript and not from memory; `<PREFIX>-log` itself appears in it (it ran — if it is absent, the derivation is wrong)
4. [ ] Body is 1–3 sentences, no `What:` label
5. [ ] `Deployed:` line included when a deploy occurred this session (env + url sourced from the deploy-owning skill's report); omitted otherwise
6. [ ] `Addresses:` carries the roadmap `**Id:**` the pm step confirmed, or the line is omitted — never a guessed id
7. [ ] `Decisions:` records every gate that came up with its true `user` / `timeout` / `agent` / `pilot-auto` origin — exactly one of those four words in the parentheses, nothing else; every `parked` says what would answer it; every value is a plain word; every `approved` sits in an entry that also cites the commit or an `**Addresses:**` id for the work it authorised; `graph.py check-decisions` exits 0
8. [ ] `Checklist:` line omitted when nothing was updated
9. [ ] No field outside the closed set above — leftover scope went to `docs/roadmap.md`, unrunnable verifications to `UAT-deferred:`
10. [ ] `docs/project-log.md` committed with `log: <short title>`
11. [ ] `graph.py build` run after the commit (or its failure noted in the handoff)
```

---

## § tosk-review/SKILL.md

```markdown
---
name: <PREFIX>-review
description: Code review and verification gates. Use when reviewing a diff (the built-in bug hunt, the security slots, the UI check), when issuing review findings (evidence before blocking), when deciding security findings, or before claiming success (verify with evidence).
license: MIT
---

# <PREFIX>-review

Static reference content — load the right reference for the situation. No `## Reference Sync` (this skill ships its references; the project does not author them). The exceptions are `references/vex.yaml`, `references/scanners.yaml` and `references/scan-baseline.txt`, which are project state rather than shipped content — keep them current per the checklist below. `scripts/scan.py` and `scripts/findings.py` are copied verbatim from the plugin and never edited here.

**Core principle:** Evidence before claims — a finding blocks only once its cited lines are read.

## Read Map

```
SITUATION?
│
├─ Reviewing a diff — every       → references/requesting-code-review.md
│  review reads both files           + references/security-review.md
├─ Issuing review findings (you   → references/issuing-findings.md
│  are the reviewer, e.g. <PREFIX>-qa)
├─ Deciding security findings     → references/security-review.md § Triage
│  (which of these actually
│  matter?)
├─ About to deploy to prod or     → references/security-review.md § Before ship
│  push
├─ Reviewing a UI change (does it → <PREFIX>-design/references/ux-patterns.md
│  match how this app already      + <PREFIX>-design/references/voice.md
│  does this, and does its copy
│  follow the voice rules?)
└─ About to claim success         → <PREFIX>-debug/references/verification.md
```

## References

- `references/requesting-code-review.md` — the bug hunt: Claude Code's built-in `code-review` skill on the range under review, and how to wait for and weigh its findings
- `references/issuing-findings.md` — evidence requirements for review findings (no blocking finding without file:line)
- `references/security-review.md` — what the model does with what the security slots find: recon→verify, a VEX status per finding (§ Triage), the task-review steps and the one question no tool asks — values a model chooses — plus new package names (§ Task review), and the scans, Claude Code's `/security-review` and the hold rule before anything ships (§ Before ship)
- `references/vex.yaml` — the VEX status held for every finding this project has decided, so a settled one is never re-decided. Project state: written by the review, at ship, and by `/audit`
- `references/scanners.yaml` — the security slots: which tool fills each, when it runs (task, ship or deploy), and what it sends off the machine. Project state: install and upgrade fill it
- `references/scan-baseline.txt` — findings that existed before the slots ran: `/audit`'s backlog, never a hold. Written only by `scan.py baseline`
- `scripts/scan.py` + `scripts/findings.py` — run the slots in parallel, read their output, decide what is new and what holds, and name the **signals** only the user may accept — a change to the files that decide the checks, a new suppression, text aimed at an AI reviewer, a finding the same push decided `not_affected`; `security-gate.sh` calls `scan.py gate`, which reads the slots, path map and baseline as pushed and makes the push ask the user about each signal. A work branch holds only on what the change introduced: an advisory against a package the range did not add or move was published on its own clock and is the watch's. `scan.py ship-check` answers the other question, whether anything going live has a known critical (`security-review.md` § Going live)
- `scripts/watch.py` — the advisory watch: re-checks the whole dependency tree when its record is over 24 hours old, detached, from every task scan and session start, and is the one count of open security work every report prints (`watch.py open --line`)
- `<PREFIX>-design/references/ux-patterns.md` — how this app already does a thing: a UI change that stands up a second pattern beside an existing one, a waiting, choosing or optional-depth state that misses its baseline without a recorded divergence, or a visual value absent from `design-tokens.md`, is a finding (single source of truth — owned by `<PREFIX>-design`)
- `<PREFIX>-design/references/voice.md` — how this app writes: a user-readable string that breaks a rule or shows a word listed in § Vocabulary is a finding (single source of truth — owned by `<PREFIX>-design`)
- `<PREFIX>-debug/references/verification.md` — completion verification gates (single source of truth — owned by `<PREFIX>-debug`)

## Update `references/vex.yaml` and `references/scanners.yaml` when:

- [ ] A tool was added, swapped, or dropped for a slot, or its command or `paths:` changed — edit its `scanners.yaml` entry. A slot's tool changed → run `scan.py baseline` again, so the new tool's existing findings start as backlog

- [ ] `scan.py` printed a `NEW` finding — add its decided statement; `under_investigation` still counts as undecided and holds the ship
- [ ] A carried dependency's package version moved — the old status was decided against the old version; re-assess
- [ ] A finding was decided this invocation — write its `status`, and the `path` + `action` + `cwe` or the `justification`
- [ ] An `affected` one was remediated — set `fixed` with the commit; never delete the statement
- [ ] A compensating control was added, removed, or stopped covering the path it was recorded against
```

Include the `ux-patterns.md` + `voice.md` read-map branch **and** their `## References` entries only when `<PREFIX>-design` is part of this install; omit them otherwise (a branch pointing at a file no backend-only project has is a dead route).

**Also create these reference files when installing `<PREFIX>-review`:**

`references/requesting-code-review.md`:

````markdown
# Requesting Code Review

The bug hunt is Claude Code's built-in `code-review` skill: correctness bugs and CLAUDE.md breaks in the commits you name. It does not cover security (`security-review.md`) or UI patterns (`<PREFIX>-design`) — run those branches too.

1. **Name the range.** Use the `code-review` skill with the range under review as its only argument — `<base>..HEAD`, the task's commits or the burst since the last delivery-log entry. With no argument it reviews the branch plus uncommitted work, the wrong scope mid-pipeline.
2. **No effort level, no flags.** A level passed by an agent is ignored — the review runs at the level the user last typed. Never pass `--fix` or `--comment`: a source finding takes the caller's route (`blocked` back to `<PREFIX>-dev` from `<PREFIX>-qa`, `/fix` from a top-level close-out), and findings stay in this session.
3. **Wait for it.** It runs as a background agent and its findings arrive as a notification — do not sign off or move on before they do.
4. **Each finding is a hypothesis** until you have read the cited lines — `issuing-findings.md`.
````

`references/issuing-findings.md`:

````markdown
# Issuing Review Findings

When **you** are the reviewer producing findings (running `<PREFIX>-qa`, weighing what the built-in code review returned, doing a manifest check, lint sweep, schema audit), every blocking finding requires evidence read **in this session**.

For the **defect classes** to inspect during a security pass (dependencies, committed secret files, values a model chooses, insecure defaults, dead surface), see `security-review.md` — the evidence bar below applies to each.

## Core Principle

**Read before you flag.** A finding that something is missing, wrong, stale, or out-of-sync requires reading the target file *in this session* before issuing the finding. Inferred-from-context findings are hypotheses, not findings — and blocking the pipeline on a hypothesis costs a full re-spawn cycle.

## The Rule

```
BEFORE issuing a finding that blocks the pipeline:

1. IDENTIFY: which file / line / symbol the finding is about
2. READ: the actual file (Read tool) or grep result IN THIS SESSION
3. CITE: include file:line + a short snippet in the finding
4. ONLY THEN: issue the finding

No citation in this session = not a finding. State it as
"Suspected: <claim> — verifying" and verify before blocking.
```

## What Counts as Evidence

| Finding type | Evidence required |
|---|---|
| "X is missing from file Y" | Read Y in this session, confirm absence |
| "X has the wrong shape" | Read X's definition, paste the actual shape |
| "Reference Z is broken" | Grep for Z's definition; cite zero hits OR mismatched location |
| "Test fails" | Run the test in this session, capture exit code + output |
| "Token --X is undefined" | Grep for `--X` in :root / token files; cite zero hits |

## Negative-Existence Claims

"X does not exist" requires *one* of:
- A grep across the relevant scope returning zero hits (paste the command and result), OR
- A read of the file that should contain X, confirming X is absent

A failing memory or a hunch is not evidence.

## Common Failure Modes

- **Inferring from context** — "the manifest probably doesn't have rows for patterns 8–11" without reading it.
- **Stale evidence** — citing a file you read 20 messages ago when the dev agent has since edited it. Re-read after any handoff.
- **Lint-by-feel** — "this looks wrong" without identifying the specific rule that's violated.
- **Confusing discovery and verification** — reading a file three times for layout but never grepping for the identifier you're about to flag.

## Finding Format

Every blocking finding should be structured as:

```
**Finding:** <one-line claim>
**Evidence:** <file:line> — <short snippet or grep output>
**Severity:** blocking | important | minor
```

If you cannot fill in **Evidence** with a fresh citation from this session, the finding does not block — convert it to a "suspected" item and verify first.

## Bottom Line

**Findings without evidence are noise.** Cheap to write, expensive to act on. The pipeline cost of one false-positive block is roughly 2 extra agent spawns (~$0.30–$0.60 and 3 minutes wall-clock) — far more than one extra Read or grep.
````

`references/security-review.md`:

````markdown
# Security Review

Tools find, the model decides. The security slots in `scanners.yaml` — secrets, code, dependencies, infrastructure, image, live site — detect; no AI security review runs inside the workflow; `scripts/scan.py` runs the ones a moment calls for in parallel, reads their output, and keeps only findings no `vex.yaml` statement or `scan-baseline.txt` line already covers. This file is what the model does with those: read each one, decide it, and answer the one question no tool asks. `security-gate.sh` runs the slots again at a push or prod deploy when no run covers it, so a slot is never skipped by forgetting it.

## Principle — recon → verify, evidence over artifact

1. RECON — the tool's finding: rule, file, line.
2. VERIFY — confirm a **reachable, exploitable path** (trace untrusted input → sink; confirm the endpoint is actually served). A scanner hit or a pattern alone is **not** a finding.
3. Fix the underlying **enabler**, not the literal string the scanner matched.

Read the cited lines in this session before deciding; use the `issuing-findings.md` Finding/Evidence/Severity format.

## Triage — VEX status, not severity

A scanner match is not a verdict. Three layers sit between them: the **match** (the rule fired, or your installed version falls in the advisory's range), **reachability** (the flagged code sits in a call path from your code), and **exploitability** (attacker-controlled input can traverse that path). Reachability is evidence; exploitability is the verdict.

Rank by **package** for dependencies and by **file** for everything else, never by finding: findings in one package or file share a sink and usually a single fix. Rank by **what they parse or fetch**, and among those by **how early on a route they receive it** — a parser reading user-uploaded bytes outranks a build tool with more findings and a higher score, and the multipart parser or the token library sitting in front of that parser on the same route ranks *with* it, because they read the same attacker bytes one hop earlier. Count and score never order this list. Severity enters exactly once, as a **floor**: a critical in something that ships at runtime is assessed even when it ranks below the cut.

Every finding `scan.py` prints as `NEW` gets one VEX statement in `vex.yaml`, keyed by the `key=` it printed (a dependency: the advisory id + `package: <name>@<version>`):

| Status | Means | Requires |
|---|---|---|
| `affected` | exploitable here | the path `<untrusted source> → <file:line> → <vulnerable API>`, an action, and a CWE id. For a code finding (the code slot) the action names the `custom-tests.yaml` verification the fix adds to replay the attack |
| `not_affected` | not exploitable here, or not what the tool thinks it is | one justification from the five below |
| `fixed` | remediated | the commit — and the tool no longer reports it; `fixed` but still found holds. A code finding (the code slot) also names in `check:` the `custom-tests.yaml` verification that replays the attack and shows it no longer lands, and counts as fixed only once that verification's last recorded outcome is `pass` at the fix commit or later — it re-runs whenever its files change, so a fix that breaks again fails a test, not only a scanner that may never have seen the flaw |
| `under_investigation` | seen, not yet decided | nothing — this is the untriaged state |

The five justifications **are** the triage questions, in cost order. First "no" wins:

| Ask | No → justification |
|---|---|
| Is the component shipped at all? | `component_not_present` |
| Is the flagged code real — not a test value, a placeholder, or a pattern the tool misread? | `vulnerable_code_not_present` |
| Does any call path reach it? | `vulnerable_code_not_in_execute_path` |
| Can an attacker control input on that path? | `vulnerable_code_cannot_be_controlled_by_adversary` |
| Is a control in front of it that cannot be turned off? | `inline_mitigations_already_exist` |

**A published fix comes before tracing.** When the watch names a fixed version for a package, the decision is the upgrade, not the trace: within the installed major version, one upgrade item per manifest covering every such package there; only in a new major version, one item per package, since a major upgrade changes behaviour and needs its own tests. Record each advisory it closes `under_investigation` with `addressed:` the item's id — that counts as filed, not unjudged — and nobody edits the statement again: the upgrade closes it, because the next check no longer finds it. Trace with the five questions only what has no fix, or a fix another package's pin blocks — and a critical whose package may never ship (a build or test tool), because until the upgrade lands an open critical stops every deploy.

Anything surviving all five is `affected`. A path you cannot write down is not a finding — record the status and keep moving. "Low severity" and "we'll get to it" are not justifications. Where the tool has its own way to silence a finding (an ignore file, an inline comment, its baseline), add it beside a `not_affected` statement with the same reason, so the tool stops reporting it too — the push then asks the user, because a suppression is a signal.

**What holds is decided in `scan.py`, not here:** an undecided new finding; an `affected` one the tool rates above low or does not rate; a `fixed` one still reported, or a code one whose replay has not passed; a slot that errored twice, which includes a tool that exits with anything but 0 or 1: osv-scanner writes an empty report when it cannot reach its database. A slot with no tool installed is `empty` — reported on every close-out, never a hold. A finding listed in `scan-baseline.txt` existed before the slots ran: it is `/audit`'s backlog and never holds a work branch. A known critical is the exception at the moment of going live (§ Going live). **A signal is not yours to settle**: a change to `scanners.yaml`, `scan-baseline.txt`, the review scripts, the hooks, `settings.json`, a `.gitattributes` at any depth (it can mark a file binary and hide what it adds) or a slot's own config and ignore files (its `controls:`); an added line carrying a slot's suppression (its `suppress:`); text in the change addressed to an AI reviewer; a new finding above low that this push itself decided `not_affected`; a `ship_until:` this push sets; a critical it clears for itself; and an edit to the ship check's action or to a workflow that runs it. `scan.py` prints each as a `SIGNAL` line and the push asks the user — the run that brought a finding in never clears it alone.

**The fifth justification is strict.** It means protection that cannot be subverted by the attacker and cannot be configured or disabled by the user, and it cites the control's `file:line`. Bearer-only auth qualifies — there is no ambient credential to steal and no setting that creates one. Left loose this is the one unverifiable justification, and it swallows the other four.

**A control that can be turned off is a compensating control, not a justification.** A WAF, DDoS protection, a rate limit, a network policy, an auth gateway: real risk reduction, living outside the repo, going stale silently. The status stays `affected` and the control lowers the priority of the item filed for it — it never closes anything. Record three things or it is a claim rather than a control: what the control is, evidence it is active **on this path** (the rule matched *this route*, and where that was observed), and the known bypass class.

**A status held at the same package version is not re-decided** — carry it forward. A dependency's version bump never turns a decided advisory into a hold; `/audit` re-opens it at the new version.

The same three questions decide a **misconfiguration**: it is a finding only when the precondition it depends on exists in this project. Permissive CORS needs an ambient credential to abuse; with bearer-only auth there is none, so it is hardening, `not_affected` with the reason.

## Task review

On every review of a task's commits:

1. `python3 .claude/skills/<PREFIX>-review/scripts/scan.py run --at task --base <base>` — `<base>` is the same base the code review's range starts from (`requesting-code-review.md` step 1: the task's base, or the last delivery-log entry for a burst); a wrong base reviews nothing and reports clean. It runs the slots whose `paths:` the task touched, on the task's changed files and commits. It prints one summary line, then each `NEW` and `HELD` finding.
2. Decide each `NEW` finding per § Triage and write its statement; commit `vex.yaml` with the task. An `affected` one that holds is a source finding — it goes back to dev like any other.
3. **The question no tool asks — values a model chooses** (projects that call a model): a URL, id, path, command or tool argument the model picks is checked against an allowlist, or against what a tool actually returned this turn, before it is shown, stored or run; model output stored and later placed in a prompt is escaped or folded like user text. The model read untrusted text to choose it, so it is untrusted input, and both Claude Code's `/security-review` and the scanners treat prompt content as out of scope.
4. **A dependency this task added**: confirm the package exists on its registry and the name is not a look-alike or a model's invention. Scanners catch known malicious packages; a brand-new name is only caught here.
5. Report the summary line as the review's `Security:` line, followed by each `SIGNAL` line it printed — they are the user's to accept at the push, never yours to clear.

## Before ship

Before anything leaves the machine — a push or a prod deploy:

1. **Setup.** No remote → nothing to push to; the close-out report says the changes shipped unreviewed. A remote without `origin/HEAD` → `git remote set-head origin -a`.
2. **Scan.** `python3 .claude/skills/<PREFIX>-review/scripts/scan.py run --at ship` — every ship slot on `origin/HEAD..HEAD`.
3. **Decide** every `NEW` finding per § Triage. Commit `vex.yaml` on its own — a commit touching only state files does not re-run the scans.
4. **Hold or ship.** `scan.py status` lists anything that holds. Each one becomes a roadmap item in `<PREFIX>-dev` step 1.5's format, worked before anything else, and nothing ships — return `held — security review` with the item ids. A slot that errored twice holds the same way and is reported as `security scan errored: <slot>`. `SIGNAL` lines are not holds you can clear: the push puts them to the user, who allows or refuses it. Inside a `/pilot` run, or with nobody attending, the push hook holds it instead — return `held — needs you` with each signal, so the report's Open block names them and the user's own push asks. Otherwise ship, and put `scan.py status --one-line` in the report.

## Going live

**Nothing goes live with a known critical vulnerability, whoever brought it in and however recently it was published.** A stored scan cannot answer that, so `python3 .claude/skills/<PREFIX>-review/scripts/scan.py ship-check` looks up everything that would ship, at that moment. It gives the same answer on every machine, from three places:

| Where | A known critical |
|---|---|
| the push hook | listed on a work branch, which still goes through; holds a push to the default branch and a prod deploy |
| `.github/workflows/ship-check.yml`, on every pull request | fails the check |
| the ship check step in each deploy workflow, after the build and before anything live changes | stops the deploy. **This one decides**: a green pull request goes stale the moment an advisory is published |

- **Two things clear one:** a `not_affected` statement, or a `ship_until:` date a person accepted, with its `ship_reason:`. A filed roadmap item is a plan, not a clearance.
- **An advisory nobody rated** is looked up under its aliases. Still unrated, it needs a decided statement.
- **No answer is not a pass.** A missing tool, a failed run or a file the tool could not read holds like a critical.
- **Only a person accepts what a change clears for itself.** The push asks them; the pull request check fails and says so, and merging over it is their answer. Never merge that one yourself, and never write `ship_until:` unless the user gave the date.
- `NOT CHECKED — … exit 127` usually means `api.osv.dev` is unreachable: in a cloud session it has to be on the environment's allowed domains.

It protects what goes live next. A critical published after a deploy is already live; the advisory watch names it when the next session opens.
````

(Verification gates content lives in `<PREFIX>-debug/references/verification.md` — `<PREFIX>-review` references it instead of carrying its own copy.)

`references/vex.yaml` — created empty at install, written by the review, at ship, and by `/audit`:

````yaml
# vex.yaml — one VEX statement per security finding this project has decided, from any slot.
# Vocabulary is OpenVEX/CSAF so the file exports; the shape is this workflow's
# (single-quoted free text, absent entry = never assessed).
#
# A dependency advisory is keyed id + package + VERSION; any other finding is keyed by the
# id scan.py printed (<slot>/<rule>/<hash>#<n>), which stays the same while the flagged line
# does. For a dependency, a carried status is only honest at the version it was
# decided against, so a bump re-opens the statement instead of inheriting the old answer —
# the same rule custom-tests.yaml applies to a pass carried across an untouched diff.
# A CI gate that reads this file to silence its scanner keeps the same key: it ignores an id
# only on a not_affected statement whose package version is the one installed, so a bump
# fails CI until the statement is re-decided instead of passing on the old answer.
#
# Protocol, justifications and the compensating-control rule: <PREFIX>-review/references/security-review.md § Triage
#

statements:
  - id: <GHSA/CVE/OSV id, or the key scan.py printed>
    package: <name>@<installed version>   # dependencies only
    status: affected | not_affected | fixed | under_investigation
    justification: <one of the five>     # REQUIRED on not_affected; inline_mitigations needs a file:line
    path: '<untrusted source> → <file:line> → <vulnerable API>'   # REQUIRED on affected
    sink: <repo path>                    # the file that path lands in — what joins this to the code
    action: '<what to do about it>'      # REQUIRED on affected
    cwe: CWE-<n>                         # REQUIRED on affected
    addressed: <roadmap **Id:**>         # set once an affected one is filed
    ship_until: YYYY-MM-DD               # optional — a person lets this critical go live until that date (§ Going live)
    ship_reason: '<why that is acceptable>'   # with ship_until
    check: <custom-tests.yaml name>      # REQUIRED on fixed for a code finding — replays the attack; must last pass at this commit or later
    commit: <sha7>                       # REQUIRED, every status — the code commit this status
                                         #   was decided against; on under_investigation, the one
                                         #   it was first seen at. Without it the statement is
                                         #   invisible to the graph and its age is unknowable
    compensating_control:                # optional, affected only — lowers priority, never status
      control: <waf | ddos | rate-limit | network-policy | auth-gateway | ...>
      active_on_path: '<evidence it covers THIS route, and where that was observed>'
      bypass: '<the known bypass class — why this is not a justification>'
    first_seen: YYYY-MM-DD
    ts: YYYY-MM-DDTHH:MM:SSZ
````

`path`, `action`, `reason`-shaped strings and every `compensating_control` field are **single-quoted** (double any internal `'`) for the same reason `custom-tests.yaml` quotes `assert`: they routinely carry colons, arrows and braces, which break unquoted *and* double-quoted YAML.

A statement is **never deleted** — an advisory that stops appearing in the audit output is `fixed` with the commit that removed it, because the record of what was decided and why is the whole point of the file. Deleting one returns the pass to re-deciding it from scratch the next time the id reappears.

`references/scanners.yaml` — the security slots. Created at install, filled by discovery (§ Default tools below); `scripts/scan.py` runs the entries a moment calls for:

````yaml
# scanners.yaml — one entry per tool filling a security slot. Swap a tool by editing its entry;
# nothing else changes. Results are SARIF unless `format` says otherwise.
# A slot that applies to this project with no tool installed keeps its entry with command: ''
# — reported as empty on every close-out, never a hold.

scanners:
  - name: <tool name>
    slot: secrets | code | dependencies | infrastructure | image | live-site
    at: [task, ship]                     # any of task, ship, deploy, fresh — fresh is the ship check's lookup (security-review.md § Going live)
    paths: '<ERE of files that make it run at task review>'   # blank → every change; '$NAME' → that governed-paths.conf variable
    command: '<shell command>'           # placeholders: {out} {range} {files} {url} {image}; exits 0 or 1, anything else is a failed run
    format: sarif                        # sarif | osv-json | zap-json
    sbom: '<command writing a CycloneDX SBOM to {out}>'       # dependencies only, optional
    sends: none                          # none | names (package names) | code — code only when the user named the tool
    suppress: '<ERE of the in-source comment that silences this tool>'        # an added line matching it asks the user at the push
    controls: '<ERE of this tool config and ignore files>'   # a change to one asks the user at the push
    timeout: 240                         # seconds per try; two tries stay under the push hook's 600
````

`{out}` is the file the tool writes; `{range}` is the commit range under review (`<base>..<head>` at task and ship, the whole history up to a commit for the baseline); `{files}` is the changed tracked files the entry's `paths:` match (`.` for a whole-tree run); `{url}` is the deployed url (`deploy` only); `{image}` is the built image about to go live (`fresh` only). A tool that scans a whole tree is narrowed to the changed files by `scan.py`, so a command may name a directory.

**Default tools** — what install and upgrade fill a slot with when it applies and nothing else on the machine already fills it. Recognition aids, not a whitelist: another tool fits a slot when it writes SARIF (or a format `findings.py` reads). Never pick a `sends: code` tool on your own — only one the user named.

| Slot | Applies when | Default | Entry |
|---|---|---|---|
| secrets | always | gitleaks | `at: [task, ship]` · `command: 'gitleaks git --log-opts={range} --redact --report-format sarif --report-path {out} --exit-code 0 .'` · `sends: none` · `suppress: 'gitleaks:allow'` · `controls: '\.gitleaks(ignore)?(\.toml)?$'` |
| code | source in a language Semgrep reads | Semgrep CE | `at: [task, ship]` · `command: 'semgrep scan --config p/default --metrics=off --sarif -o {out} {files}'` (`--config auto` needs metrics on) · `sends: none` (it downloads the ruleset, sends nothing) · `suppress: 'nosemgrep'` · `controls: '\.semgrep(ignore)?(\.ya?ml)?$'` |
| dependencies | a manifest or lockfile exists | osv-scanner | `at: [task, ship]` · `paths: '$DEPENDENCY_MANIFESTS'` · `format: osv-json` · `command: 'osv-scanner scan source --recursive --format json --output-file {out} .'` — or, where an image ships, the image form `/audit` Step 0 picks · `sbom: 'osv-scanner scan source --recursive --format cyclonedx-1-5 --output-file {out} .'` · `sends: names` · `controls: 'osv-scanner\.toml$'` |
| infrastructure | infra written in a form Trivy reads: Terraform, CloudFormation, Kubernetes, Helm, Dockerfile | Trivy | `at: [task, ship]` · `paths:` those files' ERE · `command: 'trivy config --quiet --format sarif -o {out} <infra dir>'` · `suppress: 'trivy:ignore'` · `controls: 'trivy(ignore)?(\.ya?ml)?$'`. Infra written only as code Trivy cannot read (a CDK app, say) → the entry stays `command: ''` with that reason in a comment — never a run that reads nothing |
| image | the deploy config ships a container image | Trivy | `at: [ship]` · `command: 'trivy image --quiet --format sarif -o {out} <image the deploy builds>'` · `controls: 'trivy(ignore)?(\.ya?ml)?$'` |
| image, at the deploy | the deploy config ships a container image | osv-scanner, because Trivy's database is a download that can be hours old | a second entry with `slot: image`: `at: [fresh]` · `format: osv-json` · `command: 'osv-scanner scan image --format json --output-file {out} {image}'` · `sends: names`. The `dependencies` entry then gets `fresh` in its `at:` when it reads the source tree; one that reads a published image keeps its `at:`, and the source form is added beside it as its own `at: [fresh]` entry with `slot: dependencies`, since a pull request has no image to read |
| live-site | Docker is available and a prod env has a url | ZAP baseline (passive) | `at: [deploy]` · `format: zap-json` · `command: 'docker run --rm -v "$PWD/.claude/scans:/zap/wrk" zaproxy/zap-stable zap-baseline.py -t {url} -J live-site.json -I; mv .claude/scans/live-site.json {out}'` |

**Installing a missing default** (install and upgrade, never asked — the user decided tools install themselves): the machine's package manager (`brew`); else `uv tool install` for a Python tool (Semgrep); else the tool's release binary from its own GitHub releases, its published checksum verified before it is put on `PATH`. An install that fails leaves the slot `command: ''` and says why — the slot reports `empty`, it never holds.

After the entries are written, run `python3 .claude/skills/<PREFIX>-review/scripts/scan.py baseline` once: every tool on a temporary checkout of `origin/HEAD`, so what already exists becomes `scan-baseline.txt` — backlog for `/audit`, never a hold — while the unpushed work is still reviewed at its first push. Report each slot's state, time and finding count. Then run `python3 .claude/skills/<PREFIX>-review/scripts/watch.py refresh` once and end the install report with its `open --line` — a new project's first pass of the loop that takes it to zero: `/audit` files the fixes, `/pilot` runs them. Nothing waits on it; the line is the status.

**The ship check on GitHub** (install and upgrade; a project whose remote is not on GitHub skips it, and the report says its deploys rest on the push hook alone):

1. Copy `../../shared/ship-check/action.yml` and `ship-check.sh` (substitute `<PREFIX>`) to `.github/actions/ship-check/`, and `workflow.yml` to `.github/workflows/ship-check.yml`. `<CHECKOUT_REF>` → the reference the project's other workflows use for `actions/checkout`, else the commit of its current release with the version in a comment.
2. In every workflow that takes a component live — each prod env in `deploy-config.yaml` with `trigger: ci`, and any other workflow that runs a prod deploy by hand — add `- uses: ./.github/actions/ship-check` after the build and before the first step that changes what is live, with `with: {image: <the image just built>}` where one ships. Several jobs deploying one build → once, in the job they all wait for. A deploy whose build and release are one command cannot take the step between them → put it before that command and say that the built image is not read.
3. Another tool than osv-scanner in an `at: [fresh]` entry → add its pinned, hash-checked download to `ship-check.sh` beside the one there.
4. **Before the first push of this**, run `python3 .claude/skills/<PREFIX>-review/scripts/scan.py ship-check` and list every critical and unrated advisory it prints: each stops the next deploy until it is upgraded, decided, or given a date by the user. Report them as Open rows with `Next: /audit`; never decide one to make the list shorter.
5. Report as the user's own step: in GitHub, Settings → Rules, require the `ship-check` check on the default branch. Until then a red check can be merged over, and only the deploy job stops it.

---

## § tosk-debug/SKILL.md

```markdown
---
name: <PREFIX>-debug
description: Systematic debugging — root cause before fixes. Use for bugs, test failures, unexpected behavior, or before claiming work complete.
---

# <PREFIX>-debug

Debugging framework. Static reference content — load the right reference for the situation. No `## Reference Sync` (this skill ships its references; the project does not author them).

## Iron Law

**NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST.** Random fixes waste time and create new bugs. Find the root cause, fix at source, validate at every layer, verify before claiming success.

## Read Map

```
Bug or issue                    → references/systematic-debugging.md (4-phase framework)
Error deep in call stack        → references/root-cause-tracing.md (trace backward)
Found root cause, hardening it  → references/defense-in-depth.md (4 validation layers)
About to claim success          → references/verification.md (evidence before claims)
```

`scripts/find-polluter.sh` bisects test pollution; documented in `root-cause-tracing.md`.

## References

- `references/systematic-debugging.md` — 4-phase framework (investigate → analyze → hypothesize → implement)
- `references/root-cause-tracing.md` — backward call-stack tracing + `scripts/find-polluter.sh`
- `references/defense-in-depth.md` — 4-layer validation (entry / business / environment / debug instrumentation)
- `references/verification.md` — completion verification gates (single source of truth — also referenced by `<PREFIX>-review`)

## Red Flags — return to read map

"Quick fix for now" · "Just try X" · "It's probably X" · "Should work now" · "Tests pass, we're done" (without rerunning).
```

**Also create these reference files and scripts when installing `<PREFIX>-debug`:**

`references/systematic-debugging.md`:

````markdown
# Systematic Debugging

Four-phase debugging framework that ensures root cause investigation before attempting fixes.

## The Iron Law

```
NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST
```

If haven't completed Phase 1, cannot propose fixes.

## The Four Phases

Must complete each phase before proceeding to next.

### Phase 1: Root Cause Investigation

**BEFORE attempting ANY fix:**

1. **Read Error Messages Carefully** - Don't skip past errors/warnings, read stack traces completely
2. **Reproduce Consistently** - Can trigger reliably? Exact steps? If not reproducible → gather more data
3. **Check Recent Changes** - What changed? Git diff, recent commits, new dependencies, config changes
   - For a file you suspect, ask the delivery graph what it already knows before re-deriving it:
     `python3 .claude/graph/graph.py history <path>` — what shipped here, what covers it, what was
     reverted. A path with a `(REVERTED)` delivery is the strongest single lead available. Skip
     silently if the script is absent or errors.
4. **Gather Evidence in Multi-Component Systems**
   - For EACH component boundary: log data entering/exiting, verify environment propagation
   - Run once to gather evidence showing WHERE it breaks
   - THEN analyze to identify failing component
5. **Trace Data Flow** - Where does bad value originate? Trace up call stack until finding source (see root-cause-tracing.md)

### Phase 2: Pattern Analysis

**Find pattern before fixing:**

1. **Find Working Examples** - Locate similar working code in same codebase
2. **Compare Against References** - Read reference implementation COMPLETELY, understand fully before applying
3. **Identify Differences** - List every difference however small, don't assume "that can't matter"
4. **Understand Dependencies** - What other components, settings, config, environment needed?

### Phase 3: Hypothesis and Testing

**Scientific method:**

1. **Form Single Hypothesis** - "I think X is root cause because Y", be specific not vague
2. **Test Minimally** - SMALLEST possible change to test hypothesis, one variable at a time
3. **Verify Before Continuing** - Worked? → Phase 4. Didn't work? → NEW hypothesis. DON'T add more fixes
4. **When Don't Know** - Say "I don't understand X", don't pretend, ask for help

### Phase 4: Implementation

**Fix root cause, not symptom:**

1. **Create Failing Test Case** - Simplest reproduction, automated if possible, MUST have before fixing
2. **Implement Single Fix** - Address root cause identified, ONE change, no "while I'm here" improvements
3. **Verify Fix** - Test passes? No other tests broken? Issue actually resolved?
4. **If Fix Doesn't Work**
   - STOP. Count: How many fixes tried?
   - If < 3: Return to Phase 1, re-analyze with new information
   - **If ≥ 3: STOP and question architecture**
5. **If 3+ Fixes Failed: Question Architecture**
   - Pattern: Each fix reveals new shared state/coupling problem elsewhere
   - STOP and question fundamentals: Is pattern sound? Wrong architecture?
   - Discuss with human partner before more fixes

## Red Flags - STOP and Follow Process

If catch yourself thinking:
- "Quick fix for now, investigate later"
- "Just try changing X and see if it works"
- "Add multiple changes, run tests"
- "Skip the test, I'll manually verify"
- "It's probably X, let me fix that"
- "I don't fully understand but this might work"
- "One more fix attempt" (when already tried 2+)

**ALL mean:** STOP. Return to Phase 1.

## Human Partner Signals You're Doing It Wrong

- "Is that not happening?" - Assumed without verifying
- "Will it show us...?" - Should have added evidence gathering
- "Stop guessing" - Proposing fixes without understanding
- "Ultrathink this" - Question fundamentals, not just symptoms
- "We're stuck?" (frustrated) - Approach isn't working

**When see these:** STOP. Return to Phase 1.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Issue is simple, don't need process" | Simple issues have root causes too |
| "Emergency, no time for process" | Systematic is FASTER than guess-and-check |
| "Just try this first, then investigate" | First fix sets pattern. Do right from start |
| "One more fix attempt" (after 2+ failures) | 3+ failures = architectural problem |

## Real-World Impact

From debugging sessions:
- Systematic approach: 15-30 minutes to fix
- Random fixes approach: 2-3 hours of thrashing
- First-time fix rate: 95% vs 40%
- New bugs introduced: Near zero vs common
````

`references/root-cause-tracing.md`:

````markdown
# Root Cause Tracing

Systematically trace bugs backward through call stack to find original trigger.

## Core Principle

**Trace backward through call chain until finding original trigger, then fix at source.**

Bugs often manifest deep in call stack. Instinct is to fix where error appears, but that's treating the symptom.

## When to Use

**Use when:**
- Error happens deep in execution (not at entry point)
- Stack trace shows long call chain
- Unclear where invalid data originated
- Need to find which test/code triggers problem

## The Tracing Process

### 1. Observe the Symptom
```
Error: git init failed in /project/packages/core
```

### 2. Find Immediate Cause
What code directly causes this?
```typescript
await execFileAsync('git', ['init'], { cwd: projectDir });
```

### 3. Ask: What Called This?
```typescript
WorktreeManager.createSessionWorktree(projectDir, sessionId)
  → called by Session.initializeWorkspace()
  → called by Session.create()
  → called by test at Project.create()
```

### 4. Keep Tracing Up
What value was passed?
- `projectDir = ''` (empty string!)
- Empty string as `cwd` resolves to `process.cwd()`
- That's the source code directory!

### 5. Find Original Trigger
Where did empty string come from?
```typescript
const context = setupCoreTest(); // Returns { tempDir: '' }
Project.create('name', context.tempDir); // Accessed before beforeEach!
```

## Adding Stack Traces

When can't trace manually, add instrumentation:

```typescript
async function processData(directory: string) {
  const stack = new Error().stack;
  console.error('DEBUG processData:', {
    directory,
    cwd: process.cwd(),
    stack,
  });

  await runOperation({ cwd: directory });
}
```

**Critical:** Use `console.error()` in tests (not logger - may not show)

**Run and capture:**
```bash
<test-runner> 2>&1 | grep 'DEBUG message'
```

**Analyze stack traces:**
- Look for test file names
- Find line number triggering call
- Identify pattern (same test? same parameter?)

## Finding Which Test Causes Pollution

If something appears during tests but don't know which test:

Use bisection script: `scripts/find-polluter.sh`

```bash
./scripts/find-polluter.sh '<artifact-to-check>' '<test-file-pattern>'
```

Runs tests one-by-one, stops at first polluter.

## Key Principle

**NEVER fix just where error appears.** Trace back to find original trigger.

When found immediate cause:
- Can trace one level up? → Trace backwards
- Is this the source? → Fix at source
- Then add validation at each layer (see defense-in-depth.md)

## Real Example

**Symptom:** `.git` created in `packages/core/` (source code)

**Trace chain:**
1. `git init` runs in `process.cwd()` ← empty cwd parameter
2. WorktreeManager called with empty projectDir
3. Session.create() passed empty string
4. Test accessed `context.tempDir` before beforeEach
5. setupCoreTest() returns `{ tempDir: '' }` initially

**Root cause:** Top-level variable initialization accessing empty value

**Fix:** Made tempDir a getter that throws if accessed before beforeEach

**Also added defense-in-depth:**
- Layer 1: Project.create() validates directory
- Layer 2: WorkspaceManager validates not empty
- Layer 3: ENV guard refuses dangerous ops outside tmpdir
- Layer 4: Stack trace logging before critical operations
````

`references/defense-in-depth.md`:

````markdown
# Defense-in-Depth Validation

Validate at every layer data passes through to make bugs impossible.

## Core Principle

**Validate at EVERY layer data passes through. Make bug structurally impossible.**

When fix bug caused by invalid data, adding validation at one place feels sufficient. But single check can be bypassed by different code paths, refactoring, or mocks.

## Why Multiple Layers

Single validation: "We fixed bug"
Multiple layers: "We made bug impossible"

Different layers catch different cases:
- Entry validation catches most bugs
- Business logic catches edge cases
- Environment guards prevent context-specific dangers
- Debug logging helps when other layers fail

## The Four Layers

### Layer 1: Entry Point Validation
**Purpose:** Reject obviously invalid input at API boundary

```typescript
function createProject(name: string, workingDirectory: string) {
  if (!workingDirectory || workingDirectory.trim() === '') {
    throw new Error('workingDirectory cannot be empty');
  }
  if (!existsSync(workingDirectory)) {
    throw new Error(`workingDirectory does not exist: ${workingDirectory}`);
  }
  if (!statSync(workingDirectory).isDirectory()) {
    throw new Error(`workingDirectory is not a directory: ${workingDirectory}`);
  }
  // proceed
}
```

### Layer 2: Business Logic Validation
**Purpose:** Ensure data makes sense for this operation

```typescript
function initializeWorkspace(projectDir: string, sessionId: string) {
  if (!projectDir) {
    throw new Error('projectDir required for workspace initialization');
  }
  // proceed
}
```

### Layer 3: Environment Guards
**Purpose:** Prevent dangerous operations in specific contexts

```typescript
async function gitInit(directory: string) {
  // In tests, refuse git init outside temp directories
  if (process.env.NODE_ENV === 'test') {
    const normalized = normalize(resolve(directory));
    const tmpDir = normalize(resolve(tmpdir()));

    if (!normalized.startsWith(tmpDir)) {
      throw new Error(
        `Refusing git init outside temp dir during tests: ${directory}`
      );
    }
  }
  // proceed
}
```

### Layer 4: Debug Instrumentation
**Purpose:** Capture context for forensics

```typescript
async function gitInit(directory: string) {
  const stack = new Error().stack;
  logger.debug('About to git init', {
    directory,
    cwd: process.cwd(),
    stack,
  });
  // proceed
}
```

## Applying the Pattern

When find bug:

1. **Trace data flow** - Where does bad value originate? Where used?
2. **Map all checkpoints** - List every point data passes through
3. **Add validation at each layer** - Entry, business, environment, debug
4. **Test each layer** - Try to bypass layer 1, verify layer 2 catches it

## Example from Real Session

Bug: Empty `projectDir` caused `git init` in source code

**Data flow:**
1. Test setup → empty string
2. `Project.create(name, '')`
3. `WorkspaceManager.createWorkspace('')`
4. `git init` runs in `process.cwd()`

**Four layers added:**
- Layer 1: `Project.create()` validates not empty/exists/writable
- Layer 2: `WorkspaceManager` validates projectDir not empty
- Layer 3: `WorktreeManager` refuses git init outside tmpdir in tests
- Layer 4: Stack trace logging before git init

**Result:** All tests passed, bug impossible to reproduce

## Key Insight

All four layers were necessary. During testing, each layer caught bugs others missed:
- Different code paths bypassed entry validation
- Mocks bypassed business logic checks
- Edge cases on different platforms needed environment guards
- Debug logging identified structural misuse

**Don't stop at one validation point.** Add checks at every layer.
````

`references/verification.md`:

````markdown
# Verification Before Completion

Run verification commands and confirm output before claiming success.

## Core Principle

**Evidence before claims, always.**

Claiming work complete without verification is dishonesty, not efficiency.

## The Iron Law

```
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
```

If haven't run verification command in this message, cannot claim it passes.

## The Gate Function

```
BEFORE claiming any status or expressing satisfaction:

1. IDENTIFY: What command proves this claim?
2. RUN: Execute FULL command (fresh, complete)
3. READ: Full output, check exit code, count failures
4. VERIFY: Does output confirm claim?
   - If NO: State actual status with evidence
   - If YES: State claim WITH evidence
5. ONLY THEN: Make claim

Skip any step = lying, not verifying
```

## Common Failures

| Claim | Requires | Not Sufficient |
|-------|----------|----------------|
| Tests pass | Test command output: 0 failures | Previous run, "should pass" |
| Linter clean | Linter output: 0 errors | Partial check, extrapolation |
| Build succeeds | Build command: exit 0 | Linter passing, logs look good |
| Bug fixed | Test original symptom: passes | Code changed, assumed fixed |
| Regression test works | Red-green cycle verified | Test passes once |
| Agent completed | VCS diff shows changes | Agent reports "success" |
| Requirements met | Line-by-line checklist | Tests passing |

## Red Flags - STOP

- Using "should", "probably", "seems to"
- Expressing satisfaction before verification ("Great!", "Perfect!", "Done!")
- About to commit/push/PR without verification
- Trusting agent success reports
- Relying on partial verification
- Thinking "just this once"
- Tired and wanting work over
- **ANY wording implying success without having run verification**

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "Should work now" | RUN verification |
| "I'm confident" | Confidence ≠ evidence |
| "Just this once" | No exceptions |
| "Linter passed" | Linter ≠ compiler |
| "Agent said success" | Verify independently |
| "Partial check is enough" | Partial proves nothing |

## Key Patterns

**Tests:**
```
✅ [Run test command] [See: 34/34 pass] "All tests pass"
❌ "Should pass now" / "Looks correct"
```

**Regression tests (TDD Red-Green):**
```
✅ Write → Run (pass) → Revert fix → Run (MUST FAIL) → Restore → Run (pass)
❌ "I've written regression test" (without red-green verification)
```

**Build:**
```
✅ [Run build] [See: exit 0] "Build passes"
❌ "Linter passed" (linter doesn't check compilation)
```

**Requirements:**
```
✅ Re-read plan → Create checklist → Verify each → Report gaps or completion
❌ "Tests pass, phase complete"
```

**Agent delegation:**
```
✅ Agent reports success → Check VCS diff → Verify changes → Report actual state
❌ Trust agent report
```

## When To Apply

**ALWAYS before:**
- ANY variation of success/completion claims
- ANY expression of satisfaction
- ANY positive statement about work state
- Committing, PR creation, task completion
- Moving to next task
- Delegating to agents

**Rule applies to:**
- Exact phrases
- Paraphrases and synonyms
- Implications of success
- ANY communication suggesting completion/correctness

## The Bottom Line

**No shortcuts for verification.**

Run command. Read output. THEN claim result.

Non-negotiable.
````

`scripts/find-polluter.sh` — create as executable file (`chmod +x` after creating):

````bash
#!/bin/bash
# Bisection script to find which test creates unwanted files/state
# Usage: ./find-polluter.sh <file_or_dir_to_check> <test_pattern>
# Example: ./find-polluter.sh '<artifact-to-check>' '<test-file-pattern>'
#
# CONFIGURE: Set your project's test runner command below
# Examples: npm test, pytest, go test ./..., bundle exec rspec, cargo test
TEST_RUNNER="npm test"

set -e

if [ $# -ne 2 ]; then
  echo "Usage: $0 <file_to_check> <test_pattern>"
  echo "Example: $0 '<artifact-to-check>' '<test-file-pattern>'"
  exit 1
fi

POLLUTION_CHECK="$1"
TEST_PATTERN="$2"

echo "🔍 Searching for test that creates: $POLLUTION_CHECK"
echo "Test pattern: $TEST_PATTERN"
echo ""

# Get list of test files
TEST_FILES=$(find . -path "$TEST_PATTERN" | sort)
TOTAL=$(echo "$TEST_FILES" | wc -l | tr -d ' ')

echo "Found $TOTAL test files"
echo ""

COUNT=0
for TEST_FILE in $TEST_FILES; do
  COUNT=$((COUNT + 1))

  # Skip if pollution already exists
  if [ -e "$POLLUTION_CHECK" ]; then
    echo "⚠️  Pollution already exists before test $COUNT/$TOTAL"
    echo "   Skipping: $TEST_FILE"
    continue
  fi

  echo "[$COUNT/$TOTAL] Testing: $TEST_FILE"

  # Run the test
  $TEST_RUNNER "$TEST_FILE" > /dev/null 2>&1 || true

  # Check if pollution appeared
  if [ -e "$POLLUTION_CHECK" ]; then
    echo ""
    echo "🎯 FOUND POLLUTER!"
    echo "   Test: $TEST_FILE"
    echo "   Created: $POLLUTION_CHECK"
    echo ""
    echo "Pollution details:"
    ls -la "$POLLUTION_CHECK"
    echo ""
    echo "To investigate:"
    echo "  $TEST_RUNNER $TEST_FILE    # Run just this test"
    echo "  cat $TEST_FILE         # Review test code"
    exit 1
  fi
done

echo ""
echo "✅ No polluter found - all tests clean!"
exit 0
````

`scripts/find-polluter.test.md`:

````markdown
# find-polluter.sh Test Documentation

## Purpose
Bisection script to find which test creates unwanted files or state pollution.

## Manual Test Procedure

### Setup Test Scenario
```bash
# Create test directory
mkdir -p /tmp/polluter-test && cd /tmp/polluter-test

# Create clean test
cat > test1.test.js << 'EOF'
console.log('Test 1: clean');
EOF

# Create polluter test
cat > test2.test.js << 'EOF'
const fs = require('fs');
fs.mkdirSync('.git', { recursive: true });
console.log('Test 2: creates pollution');
EOF

# Create another clean test
cat > test3.test.js << 'EOF'
console.log('Test 3: clean');
EOF
```

### Run Script
```bash
# Run with your project's test runner (edit TEST_RUNNER in the script first)
./find-polluter.sh '.git' '<test-file-pattern>'
```

### Expected Output
```
🔍 Searching for test that creates: .git
Test pattern: <test-file-pattern>

Found 3 test files

[1/3] Testing: ./test1.test.js
[2/3] Testing: ./test2.test.js

🎯 FOUND POLLUTER!
   Test: ./test2.test.js
   Created: .git
```

### Cleanup
```bash
rm -rf /tmp/polluter-test
```

## Test Results

✅ Script logic verified
- Correctly iterates through test files
- Detects pollution creation
- Reports the polluting test file
- Exits early when polluter found

## Usage Notes

**Prerequisites:**
- Test runner must be configured and installed
- `TEST_RUNNER` variable at top of script must match your project's test command
- Test pattern must match actual test files
- Pollution path must be accurate

**Customization:**
Edit the `TEST_RUNNER` variable at the top of `find-polluter.sh`:
```bash
# Default (Node.js projects)
TEST_RUNNER="npm test"

# Python projects
TEST_RUNNER="pytest"

# Go projects
TEST_RUNNER="go test ./..."

# Ruby projects
TEST_RUNNER="bundle exec rspec"
```

## Common Use Cases

1. **Find test creating .git directory:**
   ```bash
   ./find-polluter.sh '.git' '<test-file-pattern>'
   ```

2. **Find test creating node_modules:**
   ```bash
   ./find-polluter.sh 'node_modules' '<test-file-pattern>'
   ```

3. **Find test creating specific file:**
   ```bash
   ./find-polluter.sh 'unwanted-file.txt' '<test-file-pattern>'
   ```
````

---

## § <PREFIX>-design/SKILL.md (conditional — create when frontend/website domain skill is present)

This skill is created in addition to the frontend domain skill whenever the project has an HTML/CSS/JS website or UI framework. The frontend skill owns files; the design skill owns visual and interaction decisions.

```markdown
---
name: <PREFIX>-design
description: Visual authority for <PROJECT>. MUST be invoked before any color, gradient, font, spacing, or CSS custom property decision — including declaring `--color-*`, `--font-*`, `--space-*` variables, picking hex values, or modifying typography — before adding or changing any UI surface or interaction pattern, before writing or changing any user-readable string, and before any icon is added or replaced. Owns the <PROJECT> design system — palette, tokens, typography, surface system, interaction patterns, user-facing copy, iconography.
---

# <PREFIX>-design

Visual and interaction authority for all <PROJECT> UI decisions. No other skill is permitted to invent visual values, to invent a second way to do something the app already does, to write user-facing copy that skips `references/voice.md`, or to author icon artwork.

> **External skills.** Design intelligence: `ui-ux-pro-max`. Asset generation (icons, artwork): `visual-assets`. Replace either name with your preferred skill — everything else refers to them by role, so a swap changes only this note.

When the user asks to explore design alternatives for a specific component, use `ui-ux-pro-max` to generate variants — but constrain it to the <PROJECT> design system (palette, fonts, surface, and the patterns already in use). Do not propose styles or palettes outside the existing system.

**Before deciding anything, run the consistency sweep in `references/ux-patterns.md`.** How this app already does the thing you are about to build is an input, not an afterthought.

## When this skill MUST be invoked

Other skills (especially `<PREFIX>-frontend`) **must** invoke this skill before:
- Declaring or modifying any CSS custom property (`--color-*`, `--font-*`, `--space-*`, `--radius-*`, `--shadow-*`, etc.)
- Picking or hard-coding any color value (hex, rgb, hsl, named)
- Defining or modifying gradients
- Choosing font family, weight, or size
- Adjusting spacing, radius, shadow, or other visual scales
- Adding a new visual surface (card, panel, modal background)
- Adding or changing a **user-facing surface or interaction pattern** — a dialog, an empty state, a loading state, inline validation, a toast, a nav entry, where the primary action sits
- Writing or changing any **user-readable string** — a label, an instruction, an error, a status line, legal copy. Read `references/voice.md` first; a copy edit skips the consistency sweep, never the voice rules
- Adding, replacing, or restyling an **icon**

If a value already exists in `references/design-tokens.md`, reference it. If not, this skill defines it (and adds it to the tokens file) — never the calling skill. The same holds for behavior: if `references/ux-patterns.md` records how this app does something, follow it; if it doesn't, sweep the code, decide, and record the decision there.

## What this skill owns
- Color palette (exact hex values and gradient stops) — see `references/design-tokens.md`
- CSS custom properties and design variables
- Typography system (font families, weights, sizes)
- Dark/light surface system
- Component visual patterns
- Interaction patterns across the whole app, including the baseline waiting, choosing and optional-depth states — see `references/ux-patterns.md`
- User-facing copy — see `references/voice.md`
- Iconography — where icons come from and how a missing one is made — see `references/ux-patterns.md § Iconography`

## References
- `references/design-tokens.md` — color palette, CSS vars, typography, spacing (immutable constraints — do not override without explicit instruction)
- `references/ux-patterns.md` — app-wide pattern inventory, the consistency sweep, the baseline interaction states, and the icon rule
- `references/voice.md` — the writing rules every user-readable string meets, this app's internal words and their user-facing replacements, and what the product will not do

## Reference Sync
Verify before finishing any <PREFIX>-design invocation:
- [ ] `references/design-tokens.md` lists all current design tokens and CSS custom properties
- [ ] Every newly introduced visual value (color, gradient, font, spacing) has a corresponding entry in `design-tokens.md`
- [ ] No removed tokens or renamed classes still referenced
- [ ] Every pattern decision made this invocation has a row in `ux-patterns.md § Inventory`, carrying its verdict (match / migrate / diverge) and, for a divergence, its reason
- [ ] Every icon added or replaced this invocation names its source in `ux-patterns.md § Iconography` — the set entry it came from, or the brief the asset skill was given
- [ ] Every internal word this invocation kept off a surface has a row in `voice.md § Vocabulary`, and every limit a surface now states has a row in `voice.md § Won't do`
```

**Also create these reference files when installing `<PREFIX>-design`:**

`references/design-tokens.md`:
```markdown
# Design Tokens

<!-- Fill in: color palette (hex values), CSS custom properties, typography (font families, weights), spacing scale, surface colors, glow/shadow values -->
```

`references/ux-patterns.md`:
~~~markdown
# UX Patterns — <PROJECT>

How this app already does things. Read before building a surface; write after deciding one.

This file **indexes** the code — it never replaces it. An absent row means nobody has swept for that
pattern yet, never that no precedent exists.

## Inventory

| Pattern | Canonical implementation | Rule |
|---|---|---|

<!-- Fill in: one row per pattern this app has settled — e.g. confirming a destructive action, an
     empty list, a form field rejecting input, loading, toast, where the primary action sits, icon
     usage. "Canonical implementation" is a `path:line` a reader can open; "Rule" is the one
     sentence a new site has to satisfy. Add the row the moment a decision is made — including a
     deliberate divergence, whose reason goes in the same row. -->

## Consistency sweep

Run before writing code for any user-facing surface. It fires when a surface or pattern is
**introduced or changed** — not on copy edits or logic fixes inside existing markup, which would pay
the cost for nothing.

1. **Name the pattern** in this app's own terms — the thing a user would recognise ("confirming a
   destructive action", "an empty list", "a field rejecting input"), not the component's name.
2. **Look it up** in § Inventory. No row → sweep the code: the frontend skill's owned paths
   (`.claude/hooks/governed-paths.conf`) and its `references/component-manifest.md` say where the
   sibling surfaces are. Read two or three of them, not one — a single example is a coincidence.
3. **State one verdict before writing code:**
   - **match** — the existing precedent wins. The default, and the answer whenever the difference
     would be taste rather than a fix.
   - **migrate** — the new form is genuinely better, so the old sites move with it. Cover the
     siblings in this task when it is a handful; otherwise build the new form here and append a
     roadmap `[improvement]` / `[tech-debt]` item naming the sites left behind (`<PREFIX>-dev` step
     1.5 owns that append). Never leave the app with two live answers and no record of which wins.
   - **diverge** — this surface genuinely needs to differ. Allowed **only** with the reason recorded
     in § Inventory. An unrecorded divergence is indistinguishable from an oversight, which is the
     failure this file exists to catch.
4. **Record it** — the new pattern, the new site, or the divergence — before finishing. The next
   sweep is only as cheap as this write.

## Baseline states

Shipped defaults for the states every app has, whether or not § Inventory has swept them yet. An
Inventory row may **diverge** from one, with its reason, exactly as the sweep allows; an unrecorded
difference is a finding. Each ends with the observation that proves it, so a `type: UX` verification
at a phone viewport can walk it.

1. **A wait under a minute shows motion and says how long.** A label with an ellipsis is not a
   state: a static "loading…" reads as frozen. *Proven by:* something moves, and the copy names a
   duration.
2. **A wait over a minute shows countable progress.** A count of done out of total, an estimate
   taken from how long this has taken before, placeholders that fill as each result lands, and a
   stall message once the usual time has passed. Without them the user cannot tell slow from stuck.
   *Proven by:* the count advances and a placeholder fills before the wait ends.
3. **A choice with a visual consequence shows the consequence.** A swatch with a one-line mood, or a
   sample, never a bare label: users cannot picture what a name will produce. *Proven by:* every
   option renders its preview.
4. **Optional depth is collapsed by default**, behind one sentence saying what the default already
   did. Detail some users want should not block the rest. *Proven by:* the step completes with the
   section closed, and the sentence says what happened without it.
5. **A phone shows only what the next action needs.** Everything on a phone screen, text or not,
   must earn its place there: explanations, caveats, secondary counts, metadata, legends, helper
   text, repeated labels and anything decorative go one tap away or are cut. Room on a desktop
   layout is never the reason something appears on a phone. Too much at once reads as noise, and
   the thing the screen exists for gets pushed down or covered. *Proven by:* at a phone viewport the
   primary content starts in the top third of the first screen, nothing above it wraps past one
   line, no two labels overlap, and every element moved off the screen is one tap away or
   deliberately dropped.

## Iconography

**Source** — fill in for this project:

<!-- Fill in: the icon set this project depends on (name + import convention), the directory
     generated assets live in, and the size / stroke conventions every icon must match. -->

**An icon is never hand-authored.** In order:

1. **The declared set covers it** → take it from the set, matching its neighbours' size, stroke and
   optical weight. Sitting in the same family is most of what makes an icon look right.
2. **Nothing covers it, or it is bespoke artwork** (a mark, a logo, an empty-state illustration) →
   hand it to the **asset skill named in `SKILL.md`** with a complete brief, never a one-liner:
   - the concept in plain words;
   - the platform target or the exact pixels needed — and the icon ladder, if the platform wants one;
   - the brand colour, taken from `design-tokens.md`, never re-picked here;
   - the sibling icons as reference images, so the result joins the family instead of starting a new one;
   - an output path inside this project's asset directory.

   Preview the resolved prompt with the skill's dry-run, generate, then record what was made here.
3. **Never** write icon geometry by hand (`<path d="…">` composed from a description), and never
   substitute an emoji for a missing icon. Both are logically right and graphically wrong — the
   exact failure this rule exists to prevent.

Two guards, stated by role so a swapped asset skill inherits them:

- **No interview, no gate.** An image skill's own workflow interviews the user and confirms before
  spending. Neither question reaches the user from inside a pipeline subagent, so it hangs until the
  watchdog kills the agent and the pipeline stalls. The brief above *is* the answer to those
  questions — pass it complete and generate without asking.
- **A missing credential is `blocked`, never a fallback.** These skills gate on an API key (for
  `visual-assets`, `GEMINI_API_KEY` in the environment). If it is unset, report the icon blocked,
  name the variable, and stop. Reaching for a hand-drawn stand-in because generation was unavailable
  is the failure, not the recovery.

*(With `visual-assets` the brief maps to `--target` / `fit.py --icon-set` for platform sizes and icon
ladders, `-r` for reference images, `--brand-color` for the token colour, `-o` for the asset
directory, and `--dry-run` for the preview.)*
~~~

`references/voice.md`:
~~~markdown
# Voice — <PROJECT>

How every user-readable string is written: labels, instructions, errors, status lines, legal copy.
Read before writing copy; the rules apply to a one-word edit exactly as to a new surface. These
rules decide how a string reads; whether it appears on a phone at all is `ux-patterns.md § Baseline
states` 5.

## Rules

1. **Use the user's words.** No internal noun, version token or identifier (a run id, a job id) on
   any surface. An internal name reads as "what does that mean?". § Vocabulary lists this app's.
2. **Say the outcome, not the mechanism.** What the user gets, not how it is produced. Users who
   are told the mechanism still cannot say what they will receive.
3. **No em dashes in any user-readable string, legal copy included.** Readers take them as a sign
   the text was machine-written and trust the product less. Use a full stop, a comma or a colon.
4. **Say what the product will not do on the step where the expectation forms**, never on the
   result. A limit learned at the end reads as a defect. § Won't do lists this app's.
5. **Put the instruction above the control it explains**, as one imperative sentence. An
   instruction below the control is found after the mistake.
6. **A toggle names its effect in both states.** Two labels that each name only a state read as two
   unrelated buttons.
7. **Open each step with the plan:** what the user gets, how many, and what varies between them.
   Without it users assume one result where several are coming.
8. **Anything the user must read to decide is at least 13px on a phone.** Smaller text before a
   decision is skipped, and the decision is made blind. The type scale in `design-tokens.md` holds
   the value.

## Vocabulary

Internal words that must never reach a surface, and what the user sees instead.

| Internal word | User's word |
|---|---|

<!-- Fill in: one row per pipeline noun, model term, status code or identifier this app's code
     uses that a user would not. Add the row the moment a surface is written without it. -->

## Won't do

What the product does not do, and the step where a user would first expect it.

| Does not | Stated on |
|---|---|

<!-- Fill in: one row per limit a user could reasonably assume away, with the surface that says
     so. The row exists so the limit is stated once, early, and the same way everywhere. -->
~~~

---

## § tosk-deploy/SKILL.md

```markdown
---
name: <PREFIX>-deploy
description: Deploy authority for <PROJECT> — single source of truth for how it deploys. Invoked by the <PREFIX>-dev deploy step (target=non-prod) and the /code|/fix --prod prod step (target=prod); not triggered autonomously. Reads references/deploy-config.yaml, runs the right deploy command per affected component/env, respects gates, verifies the result is reachable, and reports env + url so <PREFIX>-log can record the deploy.
---

# <PREFIX>-deploy

Single source of truth for *how* <PROJECT> deploys. Agents and other skills delegate here — no deploy logic lives anywhere else.

## Deployment

Read `references/deploy-config.yaml` before any deploy action.

**Env kinds.** Every env declares exactly one of `run:` (a **serve-env** — a long-lived process, started only at the command top level, never deployed), `deploy:` (a **ship-env** — a terminating deploy command or CI-push description, run here) or `invoke:` (an **invoke-env** — a job that runs to completion and exits: a batch run, a scheduled task, a one-shot function). Serve-envs and ship-envs carry a `url`; an invoke-env answers at no address and carries none. Everything that walks a component's envs in declaration order **passes over** an invoke-env rather than stopping at it — an env that cannot answer is not the same as no env left, and conflating the two reports a component down that was never up.

**Caller contract.** Caller passes `target`:
- On a machine that cannot deploy, either target → deploy nothing and return per § Pull request 5.
- `target: non-prod` → deploy only to the **first** non-prod env **with a `deploy:` command** (declaration order). Serve-envs (`run:`) are never deployed — they are started at the command top level, not here. If a component has no non-prod ship-env, return silently for that component. **Early exit:** if no component in the yaml declares a non-prod ship-env at all, report `non-prod: no-op (no non-prod ship-env declared)` immediately — don't walk components one by one.
- `target: prod` → deploy only to the env named `prod`. If `prod` is not declared (pre-launch component), return silently. Otherwise the caller has already passed `<PREFIX>-review` § Before ship: the `security-gate.sh` hook refuses this call until it has, and the hook runs before this skill loads. The hook cannot see an image that is not built yet, so for a component that ships one, run `<PREFIX>-review` § Going live's `ship-check --image <the built image>` between the build and the step that makes it live, inside the deploy script where one command does both; exit 2 or 3 → stop there and return `held — security review`.

Never deploy across the boundary regardless of caller request. `<PREFIX>-dev` always passes `non-prod` (mid-pipeline, so `<PREFIX>-qa` tests a running stack). `target: prod` is passed only by the top-level `/code --prod` / `/fix --prod` command step **after** QA sign-off — never by a subagent, because the prod gate below needs `AskUserQuestion` and that only reaches the user at the top level. If `target: prod` is ever requested from a context where `AskUserQuestion` can't reach the user (i.e. invoked inside a subagent), refuse and return without deploying — prod requires the top-level command.

**Fill-in pass** (before any deploy action, for the resolved target env):
- Required per ship-env: `deploy`, `url`. Required per serve-env: `run`, `url`. Required per invoke-env: `invoke` only — it answers at no address, so a `url` is not a gap to fill and must not be asked for. `verify:` is required of a component that declares any serve-env or ship-env, and must be absent from one whose envs are all invoke-envs; neither case is ever filled by inventing a url.
- If any required field is missing or empty, batch every gap into a single `AskUserQuestion`. Apply the answers back to `deploy-config.yaml` and commit with `chore(deploy-config): fill <env> values` before proceeding.
- Never invent values; never write placeholder text like `<fill in>`.

**Per affected component**, resolve `verify:` to its named env. A component with **no `verify:` line** — the shape a component whose only envs are invoke-envs takes — has nothing to deploy here and nothing that reachability could prove. The caller contract above already returns silently for it, since it declares no ship-env, and this skill **never runs an `invoke:` command**: a job runs on the project's own schedule or trigger, not on a deploy. Report it as `<component> → no deployable env` and move on. The missing `verify:` is the correct state for that shape, not a gap to fill. Otherwise:
- `verify:` names a **serve-env** (`run:`) → check its `url` (suffixed by `health_path` if set, else `/`) returns HTTP 2xx/3xx. If not reachable, **do not auto-start it** — when this skill is invoked from the `<PREFIX>-dev` subagent, `AskUserQuestion` (and a long-running server process) can't be driven from there. Report `<env> not running — start with envs.<env>.run` and return without deploying; the caller surfaces it and the user (or the command's ensure-stack step) starts it, then re-runs.
- `verify:` names a **ship-env** (`deploy:`) → run its `deploy`, wait for it to finish, then confirm its `url` (suffixed by `health_path` if set, else `/`) returns HTTP 2xx/3xx. A non-2xx/3xx, a timeout, or no answer after the deploy finished → return **`deploy: unhealthy — <env> <url> <status>`** and stop: the caller treats it as a stop condition (nothing further ships, `/revert` is the Next); never report `deployed` on a failing health check, and never retry the deploy to make it pass.
- `verify:` names an **invoke-env** (`invoke:`) → a job that runs to completion proves nothing by being reachable. Report `<env> cannot verify — invoke-envs serve no url; point verify: at a serve-env or ship-env` and return without deploying. This is a config error, not a deploy failure, so say which field is wrong.

**Gates** (per env):
- `gate: auto` → run the deploy command directly. Default for any env not named `prod`.
- `gate: user_confirm` → build a context block from values that resolve, omitting any whose source is empty:
  - `env: <name>`
  - `url: <envs.<env>.url>`
  - `command: <envs.<env>.deploy>`
  - `trigger: <manual|ci>` (+ `workflow: <ci-workflow-file>` when `trigger: ci` and the workflow file is known)
  - `commit: <git rev-parse --short HEAD>`
  - `branch: <git rev-parse --abbrev-ref HEAD>`

  Pass the block as `AskUserQuestion` context, ask "Deploy to `<env>`?" with options Yes / No. On Yes, run the deploy command. On No, return `gate: declined` and skip. If the question goes unanswered (timeout), return `gate: unanswered — parked` — never proceed, and never treat silence as consent; the caller parks and resumes when the user responds. The gate runs **inside this skill's turn** — never return control to the caller before the question is answered or times out. Default for any env named `prod` even if the field is omitted.

  **Pre-authorization:** a top-level command caller may pass `preauth: user shipped at Step 0.5` — the user answered the command's Ship question and the caller has verified its cleanliness conditions (clean sign-off, no timeout-auto-decisions, shipped set = reviewed set). With `preauth`, skip the question and proceed, recording `gate: pre-authorized (Step 0.5 Ship)` in the report. Accept `preauth` only from the top-level command (never a subagent), and never infer it — no explicit `preauth` field, no skip.

**Triggers** (per env):
- `trigger: manual` → run the deploy command in this session.
- `trigger: ci` → do **not** run the command. Describe the push/PR that fires the real deploy, then return. When combined with `gate: user_confirm`, still gate via `AskUserQuestion` before describing the action.

**Pre-launch guard:** if the requested env is not declared in `deploy-config.yaml`, do not attempt the deploy. Declaring a new env (for example, a frontend gaining `envs.prod` at GTM) is an explicit decision — update the yaml first.

**Report:** after any deploy, emit one line per component in the form `<component> → <env> · <url>` so `<PREFIX>-log` can include it in the delivery log entry.

**Live site:** after a healthy prod deploy, when `<PREFIX>-review/references/scanners.yaml` has an entry `at: [deploy]`, run `python3 .claude/skills/<PREFIX>-review/scripts/scan.py run --at deploy --url <the prod url>`. Decide each `NEW` finding per `<PREFIX>-review` § Triage and file each `affected` one as a roadmap item — the deploy already happened, so nothing is undone and nothing waits. Add its summary line to the report.

## Build inputs

A ship-env's build must produce what was verified, not whatever the package index serves on the day it runs. A floating range lets the resolver move a package **down** to fit a new release elsewhere — no commit, no warning, no failing test, so nothing keyed on git sees it: one rebuild of unchanged code dragged an agent runtime from 2.x to 1.x to fit a web-framework release, and every prod run crashed. Two rules, both carried in the project's own manifest and build file:

- **Critical packages resolve to one exact version** — an exact pin in the manifest, or a committed lockfile the build installs verbatim. A package is critical when the core journey stops if it breaks: the framework the app runs inside, an SDK for a paid or external service, a library whose types or schemas other code reads, or one that has broken a build before. **The exact pin is the list** — there is no second one. Everything else keeps its floor and floats, so routine updates land on their own. Keep the set small: every pin is raised by hand, through `/fix` or `/code` like any source change, and a version conflict then fails the build loudly instead of downgrading in silence.
- **The build runs a start-up check inside the built artifact and fails on error**, so nothing that cannot start reaches traffic. It covers what the pins do not — the floating packages and the critical ones' own dependencies — by constructing what the app builds at start-up (tool declarations, route tables, schema models) and running one operation of each floored package the core journey uses. In a container build it is a `RUN` line after the install.

## Pull request

Two kinds of run work on their own branch and end in a pull request: **every `/pilot` run, on any machine**, so its work never exists in one place only; and **every command on a machine that cannot deploy** — it holds no deploy credentials, as in a cloud session (`CLAUDE_CODE_REMOTE` is `true`), which is also reclaimed when idle with everything unpushed on it. A project with no remote commits where it is.

1. **The branch.** On the default branch → fetch, and create `run/<short name>` from its remote tip. On a work branch → stay, unless its pull request has merged: then start a new one the same way. A session that was given a branch uses that one.
2. **Push after each finished task**, and after each stage a `/pilot` run saves. First read `references/deploy-config.yaml` and the CI workflow it names: when a push to any branch, or opening a pull request, fires a deploy, do not push — ask the user, and with nobody present leave it as an Open row, `push held — pushing this branch deploys <env>`. `--no-push` still means no push: say then that the work exists on this machine only.
3. **Open the pull request after the first finished task**, against the default branch, and update it at close-out: `gh api repos/<owner>/<repo>/pulls` with `title`, `head`, `base` and `body` (`gh pr` uses an API that cloud sessions refuse). The body is the close-out's Status and Open rows, plus `Merging deploys <env>` when a push to the default branch does. Its link is the report's ship state. No `gh` → push, and give the link GitHub prints.
4. **Shipping.** Approved for this run (the Ship answer or `--prod`, from a person): wait for the pull request's checks, merge it at the commit that was reviewed, with that commit checked out because the ship check reads the checkout (`gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f sha=<HEAD>`), check out and pull the default branch, and deploy from there; when merging deploys by itself, the merge is the prod action that approval covers, watched per § Push policy 4. A red check, or an exit 3 from the ship check, merges nothing. Not approved → the merge is an Open row.
5. **A machine that cannot deploy deploys nothing**, to any env, whatever `target`, `gate:` or `preauth` says: report `<component> → not deployed (this machine cannot)`. Serve-envs run there as anywhere, so what they can prove is still walked. What only a deployed env can prove is deferred, with the merge or the deploy after it as its trigger. It merges or starts a workflow only when the user asks for that in this session, saying first what it deploys: the `security-gate.sh` hook puts the same question to them, and holds it inside a run.

## Push policy

`git push` is a deploy action whenever a CI ship-env fires on push. Callers (the `/code`/`/fix`/`/pilot` close-out step, `/tweak` exit, `/tidy`, `/wrap`, `/revert`) resolve pushability here — raw pushes must not bypass this skill's gates:

0. Use the `<PREFIX>-review` skill § Before ship first. A hold means no push — return `push: held — security review` with the held items' roadmap ids, and the `scan.py status --one-line` summary either way.
1. A run that ends in a pull request (§ Pull request) follows that section, and the steps below only for merging. Otherwise read `references/deploy-config.yaml`. If any component declares a ship-env with `trigger: ci` whose deploy fires on a push to the current branch, pushing **is** shipping to that env.
2. If that env is `prod` (or gated `user_confirm`): push only after the prod gate passed this session, or after an explicit `AskUserQuestion` confirm with the same context block. Unanswered → `gate: unanswered — parked`; never push on silence. A `/pilot` close-out never asks here: without a passed prod gate it returns `push: held — pushing deploys prod`.
3. Otherwise pushing is safe — push directly.
4. **After any CI-coupled push:** watch the CI run to completion (`gh run watch` or the platform equivalent) and verify the deployed env's url/health before reporting "deployed". A push with CI still running is "deploying", not "deployed" — never end a shipping turn without the health check.

## Budget check

Run at install, at upgrade, and at the start of an unattended `/pilot` — the moments nobody else is watching the bill. Run `billing.budget_check` from `references/deploy-config.yaml` and return one line: `billing: ok — <N> budgets, each reaches a confirmed recipient`, `billing: no recipient — <budget names>` (a budget exists but its alerts reach nobody — the caller reports it as an Open row naming where to add one), or `billing: unchecked — <why>` (no `billing:` key, or the command failed). Never create, edit or delete a budget from here: the account is the user's, and this check only reports.

## Reference Sync

Verify before finishing any `<PREFIX>-deploy` invocation:
- [ ] `references/deploy-config.yaml` matches the components, envs, commands, urls, gates, and triggers currently in use
- [ ] Every critical runtime package is still pinned exactly and every ship-env build still runs its start-up check (`## Build inputs`) — a new dependency on the core journey without one is named in the report, never pinned on inference

## References

- `references/deploy-config.yaml` — per-component deploy profile (verify target, envs, commands, urls, gates, triggers, optional health_path)
```

`references/deploy-config.yaml` is **populated** during install (not a stub) — see `tpl-domain-skill.md § deploy-config.yaml schema` for the schema and `bootstrap/SKILL.md` Phase 2 for the population procedure.

---

## § tosk-test/SKILL.md

```markdown
---
name: <PREFIX>-test
description: Use when writing or performing tests for <PROJECT>. Trigger any time the user wants to verify the app works, run tests against the deployed stack, test a new feature, or perform end-to-end UI testing.
---

# <PREFIX>-test

Testing authority for <PROJECT>. Runs three tiers — **Smoke** (always), **Functional Feature Tests** (per-task verifications captured by `/code` and `/fix`), and **Regression** (on demand). Unit tests are not this skill's responsibility — they belong to domain skill Quality Checklists.

## Test Plan

**Step 1 — Select tiers** from the invoking context:

| Tier | Source | When to run |
|---|---|---|
| **Smoke** | `references/test-commands.md § Smoke` | Always, every invocation |
| **Functional Feature** | `references/custom-tests.yaml` | This task's verifications always; prior verifications whose `paths:` intersect the changed paths named in the prompt |
| **Regression** | `references/test-commands.md § Regression` + every `custom-tests.yaml` verification | Only when the resolved scope is `full` — passed as `regression_mode: full`, or resolved from the change when the caller passes `auto` (see `references/custom-tests.md § Regression scope`) |

**The end-state verification is non-negotiable.** Among this task's verifications, the one that asserts where the journey ends runs in **every** resolved scope including `smart`, on **every** invocation including `mode=retest`, and is never traded away for time. If its target is unreachable, it is reported `blocked` with a `reason` — never skipped, never quietly narrowed to the hop before it. A scope decision may change how much *else* runs; it may never decide whether the feature itself was proven. A **paid** end-state check is no exception: it runs on every invocation in its sample form, and only its full form can record `pass` (`references/custom-tests.md § Paid verifications`).

If the prompt names no changed paths and no new verifications (a bare smoke request), run Smoke only — plus Regression when `regression_mode: full`.

**Step 2 — Execute** in tier order (Smoke → Functional Feature → Regression). Report actual vs expected per tier before moving to the next.

## Smoke

Always-run baseline: service/endpoint reachability + log check. Curl templates and run commands: `references/test-commands.md § Smoke`. Smoke is liveness only — don't add a check for an endpoint already covered by an Integration/E2E verification in `custom-tests.yaml`.

## Functional Feature Tests

Per-task verifications captured up-front by `/code` and `/fix` and accumulated in `references/custom-tests.yaml`. This skill resolves *how* to verify each one at runtime — read `references/custom-tests.md` for the schema, the execution protocol (type → tool → pass criterion, including the UX/E2E screenshot rule), the prior-selection, carry-forward and paid-verification rules, how to split a large set across parallel children, and — when the caller passes `regression_mode: auto` — the regression-scope rule, before running this tier.

## Regression

Full broad suite — `references/test-commands.md § Regression` (hand-authored) plus every verification in `custom-tests.yaml`. Run only when the resolved scope is `full`. The hand-authored part holds broad invariants *not yet* captured per-task; retire a hand-authored flow only once a `custom-tests.yaml` entry covers that journey — don't duplicate a check that already runs as a typed verification.

**`full` means every prior verification is *accounted for*, not that every one is re-executed.** A prior whose `last.status` is `pass` at commit `C`, where `git diff --name-only <C>..HEAD` touches none of its `paths:`, cannot have regressed — nothing that could break it has changed. Carry its verdict forward with the commit range as the evidence rather than walking it again. The full rule, including what is never carried, is in `references/custom-tests.md § Carrying a prior forward`.

## Rules

- Run tests after every significant change before closing the task.
- **Never re-run domain unit/lint suites** — those are `<PREFIX>-dev`'s Quality Checklist gates, already run before handoff. This skill's tiers are Smoke, Functional Feature, and Regression only; a full unit suite is not an acceptable "superset" substitute for the selected tier set — it re-proves what dev proved and overrides the caller's `regression_mode`.
- **`regression_mode: smart` and `full` are pinned — `auto` is the only one you decide.** A pinned value binds in both directions: never widen it, never narrow it. **Carrying a prior forward is not narrowing** — the scope still covers it, and the carry is recorded with the commit range that proves nothing it covers changed (`references/custom-tests.md § Carrying a prior forward`). Dropping a verification for any other reason — time, cost, a guess that it is unrelated — is narrowing, and is forbidden. **Running a paid verification's sample form before the sign-off pass is not narrowing either**: its full form still runs before it can pass (`references/custom-tests.md § Paid verifications`). On `auto`, resolve the scope once per task from the paths actually changed (`references/custom-tests.md § Regression scope`) and **report the value you resolved plus the one-clause reason** — that report is what the caller puts on its `Tests:` line and the delivery log records as an agent-derived decision. An unreported resolution reads as if the caller chose it.
- Never start automated actions against live targets without explicit user confirmation.
- Use representative placeholder inputs for smoke tests; live/real targets require explicit opt-in.
- In the `/code`/`/fix` pipeline this skill runs inside the `<PREFIX>-qa` subagent and **must not** ask the user interactively — resolve each verification deterministically; if a target cannot be resolved, report that verification as blocked rather than prompting. Interactive disambiguation is allowed only when this skill is invoked directly at top level (see `references/custom-tests.md`).

## Reference Sync

Verify before finishing any `<PREFIX>-test` invocation that touches API handlers or test infrastructure:
- [ ] `references/test-commands.md` Smoke / Regression / Functional Feature Subjects match current handlers, endpoints, and run scripts
- [ ] `references/custom-tests.yaml` verifications reflect current behavior; stale `type`/`paths` corrected
- [ ] Every verification executed this invocation has its `last:` block written (including `blocked` ones, each with its `reason`) — except a paid verification whose sample form passed, which writes none
- [ ] `references/custom-tests.md` execution protocol matches the types in use
- [ ] `references/sync-checklist.md` trigger rules reflect current API surface and test tooling

## References
- `references/test-commands.md` — Smoke snippets, Regression suite, Functional Feature Subjects (data-store query helpers)
- `references/custom-tests.yaml` — per-task verifications captured by `/code` and `/fix`
- `references/custom-tests.md` — schema + runtime execution/inference protocol + prior-selection, carry-forward and parallel-split rules
- `scripts/run-checks.py` — batched execution of resolved Integration commands (`run`) and `last:` recording for every type (`record`); returns observations, never verdicts
- `references/sync-checklist.md` — when-to-update rules for the reference files
```

**Also create these reference files when installing `<PREFIX>-test`:**

`references/sync-checklist.md`:
```markdown
# Sync Checklist — <PREFIX>-test

## Update `references/test-commands.md` when:

- [ ] A handler, endpoint, or API route is added, removed, or renamed
- [ ] Request or response shape for any endpoint changes
- [ ] Auth pattern changes (session cookie format, JWT validation, API keys)
- [ ] Database schema, table/collection name, or query pattern changes
- [ ] A Smoke or Regression command no longer matches current handlers / run scripts
- [ ] Dev server port changes
- [ ] A paid set's command, sample option or failing-row naming changes (`## Paid`), or a new command reaches a paid service — then `PAID_COMMANDS` / `PAID_FULL_FORMS` in `governed-paths.conf` change with it

## Update `references/custom-tests.yaml` when:

- [ ] A functional feature entry's `assert`, `type`, or `paths` no longer matches current behavior
- [ ] A captured verification is permanently obsolete (feature removed) — delete the entry
- [ ] A verification ran this invocation — write its `last:` outcome block
```

`references/test-commands.md`:
```markdown
# Test Commands — <PROJECT>

## Smoke

<!-- Always-run baseline. Curl templates / run commands for service & endpoint reachability + log check. Fill in per stack. -->

## Regression

<!-- Full broad suite, run only on regression_mode: full. Hand-authored; grows as broad invariants are added. -->

## Paid

<!-- Test commands that spend money outside Claude: the app's own model calls, metered cloud runs. One block per
     paid set, matching its PAID_COMMANDS / PAID_FULL_FORMS entries in .claude/hooks/governed-paths.conf:
     ### <set name>
     - Full form: <command that runs every case>       — qa's sign-off pass only
     - Sample form: <command narrowed to a fixed small subset plus named cases>  — every other run, dev included
     - Failing cases: <how the full form names a failed case, so the sample can name it back>
     A set with no sample form runs only in full; a roadmap item asks for one. Empty when PAID_USAGE_CMD='none'. -->

## Functional Feature Subjects

<!-- Data-store query snippets used to pick representative subjects when executing an `Integration` verification's query driver (or an E2E verification's confirmation query).
     Fill in the query pattern for this stack, e.g.:
     # resp = table.scan(Limit=50); items = resp.get("Items", [])
     # subjects = db.query(Model).filter(Model.status.in_([...])).limit(3).all()
-->
```

`references/custom-tests.yaml`:
```yaml
# Functional Feature Tests captured by /code and /fix.
# <PREFIX>-test resolves each entry's concrete target at runtime from
# type + task + project context (deploy-config.yaml, test-commands.md).
# Entries are atomic + named so a future optional `story` grouping can be added without reshaping them.
# Schema + execution protocol: references/custom-tests.md
tests: []
```

`references/custom-tests.md`:
~~~markdown
# Functional Feature Tests — schema + execution

Per-task verifications captured by `/code` and `/fix`, stored in `custom-tests.yaml`.
Each entry is one verification — a plain statement of what must be true; this skill resolves *how* to verify it at runtime.

## Schema (`custom-tests.yaml`)

```yaml
tests:
  - name: <short-kebab-slug>        # auto-generated at capture
    added: YYYY-MM-DD
    task: '<the /code or /fix invocation that captured this>'
    assert: '<one sentence: what must be true>'
    type: UX | Integration | E2E     # UX=frontend · Integration=backend (api/data) · E2E=full journey
    paths: ["<changed path/glob>"]   # from dev's `Files changed:` (minus .claude/**); drives prior-selection
    replay: '<one shell command>'    # UX/E2E only, optional: the discovered sequence, re-runnable
                                     # through run-checks.py. It drives and captures; the agent still
                                     # reads the screenshot and judges. Stale replay → walk it by hand
                                     # and rewrite. Omit when the walk needs a mid-sequence judgement.
    last:                            # written by this skill after every run it executes
      status: pass | fail | blocked | retired  # the outcome recorded in the Evidence trace;
                                     #   retired = closed without a walk, see below
      reason: '<why>'                #   REQUIRED on blocked, fail and retired: what failed to occur,
                                     #   or what would close it. Also required on a pass reached
                                     #   through a substituted path: name the substitution and
                                     #   what blocked the real entry. Omit on a plain pass
      commit: <sha7>                 #   the code commit under test — resolved ONCE at the start
                                     #   of the run, never re-read per verification (records are
                                     #   committed as they go, so HEAD moves during the run)
      ts: YYYY-MM-DDTHH:MM:SSZ       #   UTC
```

`task` and `assert` are **single-quoted** (double any internal `'`): both routinely contain colons,
braces, or double-quotes — e.g. an assert quoting a JSON fragment like `{"key": "value"}` — which
break unquoted *and* double-quoted YAML. Single quotes survive all of those.

`type` and `paths` are the only persisted **selection** signals — both stable. The concrete target
(url / endpoint / query) is re-derived every run, never stored, so route changes can't go stale.

`last` is the persisted **outcome** signal, and it exists because without it a verification that
has been blocked for six consecutive runs is indistinguishable from one that has never run. It
records only the outcome, never the target. Absent on entries that have not run since the field
was introduced — treat a missing `last` as "never run", not as a pass.

`reason` is what makes a `blocked` row actionable: it is quoted back at the next `/code` or `/fix`
Step 0 and rendered by `graph.py open-deferrals`, so a blocked entry without one surfaces as a name
with no way to act on it — the reader learns a check is unproven and nothing about what would prove
it. Name the trigger that would close it ("no non-prod env for the worker"; "no refresh was due
during the run"), never a restatement of the assert. Single-quoted, same reason as `assert`.

`retired` closes a check that can never be walked again — its baseline code is gone, its subject was
removed, or a newer check owns the same assertion. It is the `superseded` / `expired` / `moot` verdict
of `/pilot`'s ladder written onto a verification, because `pass` is otherwise the only way out of
`open-deferrals` and recording a pass for a walk that never happened is the vacuous pass this file
forbids. Its `reason` names what removed the subject, never "not worth running". A retired check is
not a prior: selection skips it in every scope and nothing carries it. It is never deleted — the log
entry that deferred it still cites the name — and any later `record` of another status revives it.

## Execution (per verification, every run)

1. Read `type`, `assert`, `task`, `paths`.
2. Resolve the concrete target deterministically:
   - **UX / E2E** → the url of the component's **first non-prod env that declares a `url:`** in `<PREFIX>-deploy/references/deploy-config.yaml` (declaration order) — **never `envs.prod.url`**: QA runs before the prod deploy, so prod carries the old code. An env with no `url:` — an invoke-env, a job that runs to completion and answers at no address — is **passed over**, not stopped at; resolution continues to the next non-prod env. No non-prod env with a url → report the verification **blocked** (`no non-prod env url for <component> — add one with run: or deploy: to deploy-config.yaml`).
   - **Integration** → endpoint from `test-commands.md`, or subject query from `test-commands.md § Functional Feature Subjects` — whichever the assert names
3. Execute and check the predicate:

| type | how to run | pass criterion |
|---|---|---|
| UX | `agent-browser` to the resolved url; check the UI — **via the entry's `replay:` when it has one**, see below | predicate holds **and** a screenshot of the live UI was saved |
| Integration | curl/wget the resolved endpoint **or** run the data-store query — whichever the assert names — **batched, see below** | HTTP 2xx and body satisfies, or result row(s) satisfy, the verification |
| E2E | `agent-browser`: perform the UI action, then confirm the backend effect — **via the entry's `replay:` when it has one**, see below | UI predicate holds **and** a screenshot was saved **and** the backend effect is confirmed |

**Batching.** Resolve each entry's target as above, then hand them to the runner in chunks of **≤10**
rather than taking a turn per verification — every intermediate response body otherwise lands in the
transcript and is re-read on every turn after it. Every Integration entry goes through this, and so
does any UX or E2E entry carrying a usable `replay:` (below): to the runner they are all just a name
and a command. Keep a replay chunk separate and small — a browser sequence takes far longer than a
curl, and `--timeout` has to cover the slowest one in its chunk:

```bash
python3 .claude/skills/<PREFIX>-test/scripts/run-checks.py run <<'JSON'
{"entries": [{"name": "<verification name>", "cmd": "<the resolved command>"}]}
JSON
```

The runner executes the chunk concurrently (`--jobs 4`) with a 30 s per-command timeout, so ten
entries finish inside one Bash tool call — that call's own default timeout is 120 s, and a chunk
that outlives it loses every observation, not one. Pass the Bash `timeout` parameter when a chunk
could plausibly need more; never raise the runner's `--timeout` past 30 s instead, because a target
that slow is the observation (`timed out`), not something to wait longer for.

It returns one evidence-trace line per entry — command → observed result — and **no verdict**. Judge
each one yourself against its `assert`, applying the running-stack, freshness, vacuous-pass and
substituted-path rules exactly as if you had typed the command. The script has no status field to
fill in, and that is deliberate: a table of green 200s is precisely the shape that gets waved
through, and a scripted `pass` would discharge a deferral permanently.

Then **record that chunk before running the next one** — chunks, not one sweep, because the
commit-as-you-go rule below only survives a killed agent if outcomes land as they go.

Check **freshness once per target, before the chunk**, not per entry: one stale target invalidates
every row in the chunk, each reported `stale target — non-evidence`, not just the row that noticed.

**UX and E2E: discover once, then replay through the runner.** The judgement never batches — the
observation is a screenshot that has to be looked at, and the first walk genuinely discovers its steps
as the page responds. But **the steps, once discovered, are worth keeping**: re-deriving them costs
~15–20 tool calls per entry, every run, forever, and that is the single largest line in a regression
sweep (one retest of 38 browser-driven priors cost $25.23 across four children of 186, 186, 139 and
127 calls).

So after a UX or E2E entry passes, write the sequence that walked it into the entry as `replay:` — a
single shell command, `&&`-chained `agent-browser` calls or a small script under the test skill's
`scripts/`, that navigates, acts, and **saves the screenshot to a stated path**. On the next run:

- an entry with a usable `replay:` goes into the `run-checks.py run` manifest like any Integration
  entry — one call for the whole sequence instead of twenty;
- the agent then **reads the saved screenshot and judges**. The script drives; it never decides. A
  script that printed `PASS` would permanently discharge a check whose assertion nobody looked at,
  which is the vacuous-pass rule one level down;
- `replay:` that errors, or whose screenshot is missing or shows a different page, is **stale** —
  discard it, walk the entry interactively, and rewrite it. A replay is a cache of the steps, never
  evidence in itself;
- an entry whose walk needed a judgement call mid-sequence (choosing which row to click from what the
  page happened to show) has no stable sequence: leave `replay:` off and say so. Not every check can
  have one, and a wrong replay is worse than none.

Their **outcomes** are recorded exactly like everything else.

**Screenshot rule (UX and E2E):** every UX and E2E entry must take a screenshot of the actual UI at
the moment of verification — the screenshot is the evidence; DOM injection or console inspection is
not a substitute. After screenshots, run `open <paths>` via Bash so the user sees them immediately.

**Running-stack rule:** every verification runs against the actually-running deployed target
resolved above (the live url / endpoint / datastore). If that target is unreachable — typically the
serve-env isn't started — report the verification **blocked** (`target not running — start with
deploy-config \`envs.<env>.run\``). **Never** substitute an in-process test runner (FastAPI `TestClient`,
supertest, an imported app handler, etc.), and never count component/unit tests (Vitest, Jest, pytest)
as satisfying a typed verification: a source-level pass does not prove the running stack works,
and `<PREFIX>-test`'s job is to test the running stack, not dead code. Blocked is an honest result; a
faked green is not.

**Freshness rule:** before counting any evidence, confirm the target runs the code under test — a
serve-env started before the latest commits, or a cloud env deployed earlier, is running **stale**
code and its 200s prove nothing about this change. Check process start time vs the latest commit, a
build/version marker, or ask the top level to restart the serve-env. Evidence from a stale target is
reported as `stale target — non-evidence`, never as a pass.

**Evidence trace:** record one compact line per verification: the exact command or browser action →
the observed result (HTTP status + relevant body fragment, or the screenshot path — a few lines max)
→ `pass | fail | blocked`. These lines flow into the qa handoff `Evidence:` field verbatim — they
are what the user reads instead of re-testing, so concrete observations, not claims.

**Record the outcome:** after running a verification, write its `last:` block (`status`, `reason`
whenever the status is `blocked` or `fail` — **or when a `pass` was reached by a path other than the
real entry point** — `commit` = the code commit under test, `ts` = UTC now)
back to its `custom-tests.yaml` entry. Write it for every verification this run executed, including
`blocked` ones — a blocked run is the outcome that most needs a history, and it is the one that most
needs its `reason`.

**Every type records the same way** — UX and E2E included, whether or not their execution was
batched:

```bash
python3 .claude/skills/<PREFIX>-test/scripts/run-checks.py record <<'JSON'
{"commit": "<the run's pinned sha>",
 "results": [{"name": "<verification>", "status": "pass|fail|blocked|retired", "reason": "<one line>"}]}
JSON
```

It edits only the `last:` block of each named entry — the file is hand-shaped, so nothing else is
reformatted — then commits **once per call**, scoped to `custom-tests.yaml` alone so in-flight work
in the tree is never swept into a bookkeeping commit, retrying if a parallel child is holding the
index lock. It **refuses and writes nothing** on a name that is not in the file, a `blocked`, `fail`
or `retired` with no reason, a multi-line reason, or any write that would change the entry set. A refusal is a
real finding: it usually means the name drifted, not that the outcome was wrong.

**Resolve `commit` once, at the start of the run** — `git rev-parse --short HEAD` before the first
verification — and pass that same value on every `record` call. The recorder never reads `HEAD`
itself, for this reason. Do **not** re-read `HEAD` per
verification: outcomes are committed as they go (below), so HEAD moves during the run and a later
re-read would record a `test:` bookkeeping commit as the code state the check was proven against.
That would put bookkeeping commits on `VERIFIED` edges, and the carry-forward diff would measure from
the wrong end.

**Commit as you go, not once at the end.** After each verification — or each chunk of them —
`record` commits `custom-tests.yaml` with `test: record verification outcomes`, **one commit per call**
— so pass a chunk of results per call, never one. This is the rule that sets the batch size: a chunk
is what you are willing to lose, and it is also what keeps the history readable: a ~200-verification sweep recorded one at a time left
335 bookkeeping commits beside 23 real ones in two days; recorded in chunks of ≤10 it leaves ~20. An agent
killed mid-sweep (a usage limit, a watchdog) loses only what it had not yet committed; batching every
write to the end loses the whole run's record while the tallies in the transcript survive to
contradict it.
A partial sweep with intact records beats a complete one whose record died with the agent. This has
happened: one kill took ~196 verification records with it, leaving `last:` blocks reading older than
the run that had just re-proven them.

**`pass` means the assertion was exercised and held — not that nothing went wrong.** If the
condition the assertion is about never arose, the check did not run: it observed an absence, which
is not evidence. That is `blocked`, with the reason naming what failed to occur. An "at most once"
invariant on a run where the thing never happened once, a starvation check on a run where no gate
was open, a replay assertion against a job that was skipped — each is vacuous, and each looks
identical to a clean pass in the logs: zero bad lines, no violation observed. Recording it as `pass`
is worse than recording nothing, because a pass **discharges the deferral permanently** and the
invariant is never proven again. When in doubt about whether the assertion was genuinely exercised,
it was not — write `blocked`.

**A pass reached through a substituted path is still a pass — but say which path.** When the real
entry point cannot be reached and the assertion is exercised through an equivalent one (a restored
fixture instead of the live hand-off, a direct call instead of the UI that would make it), the
assertion did hold, so `blocked` would be dishonest in the other direction. Record `pass` **with a
`reason` naming the substitution and what blocked the real entry**. Without it the environment gap
disappears: a `pass` leaves `open-deferrals`, so nothing counts the obstacle, nothing escalates it
under the repeated-blocker rule, and the same substitution is re-invented on every future task
touching that surface. The `reason` is what makes it greppable, which is the whole difference
between a known limitation and an invisible one.

## Splitting a large set across parallel children

A resolved set too large for one context is split across parallel subagents — the standard shape for
a set of independent checks, and the cheap one: each child accumulates only its own share of tool
output, and the growth every turn re-reads divides with it. Two rules keep that saving from being
eaten by the split itself.

**Brief each child; never send it to read this file.** A child told to read the protocol pays for it
on *every* turn it then takes, and that cost multiplies by the number of children — it is the only
part of a fan-out that does. State the operative rules inline in the dispatch prompt instead, in a
few hundred words: the running-stack rule, the freshness rule, `pass` means exercised-and-held, the
substituted-path rule, the project CLAUDE.md's `## Shared state` paragraph (a child reads no CLAUDE.md), the evidence-trace line format, and the two `run-checks.py` invocations with
their JSON shapes — a child that has to discover the runner will take a turn per verification, which
is the cost the split was meant to divide. Give it the resolved entries with their
`type`, `assert` and target already looked up, so it starts working rather than orienting. Reading
this file is for whoever does the splitting; the children get its conclusions.

**Dispatch each slice as the verification agent the caller designates — never as a general-purpose
subagent, and never with a per-call `model`.** That agent's frontmatter fixes the three bounds this
section used to state as prose: Sonnet (a child executes and records against a brief — it neither
designs nor reviews, and its one judgment, does the observation satisfy the `assert` or is it
vacuous, is the same rule on every row; that is the fan-out priced cheap while the judgment that
decided what to fan out stays on the caller's model), a **turn cap of 60**, and no project
`CLAUDE.md` in its prefix. A prose bound did not hold — 56% of 109 measured children ran past 60
turns, median 71, max 186 — and a frontmatter cap cannot be forgotten. The caller names the agent on
its handoff's `Fanned out:` field so the saving is measurable rather than assumed.

**Bound the total tool calls, and size each slice by the *type* of check in it.** Cost is close to
**linear in tool calls** — measured at $0.032–0.047 per turn across children from 41 to 186 turns, a
1.15× spread over a 4.5× range. The quadratic growth term is real but weak at this scale, which means
**re-slicing the same work saves almost nothing and adds a prefix per child**: splitting a 186-turn
child into three would have recovered ~15% of it and paid two extra briefs. The earlier guidance here
("cost grows with the square"; "when in doubt split further") over-read a single measurement — the
lever is how many calls the work takes, not how they are distributed.

So size slices by what the checks cost, not by dividing the count evenly. Measured per verification:
a **UX or E2E check ≈ 15–20 tool calls** (each browser step is its own round trip), an **Integration
check ≈ 2–3** through the batched runner. A real run split 38 browser-driven priors four ways by
count and produced children of 186, 186, 139 and 127 calls against a stated bound of ~60 — $25.23 for
one retest — because the split ignored that every entry in those slices was the expensive kind.

Give each child **~120 tool calls of work**: roughly 6 UX/E2E entries, or 40 Integration ones, or a
mix that adds up. That figure and the agent's 60-turn cap are **one bound, not two** — measured
children average ~2 tool calls per turn, so a slice sized to ~120 calls fits under the cap, and a
slice that does not fit is the cap's job to end: the child returns `Status: partial` with an
`Unstarted:` list, and the caller re-dispatches exactly that list as a new child. **A child that
returns no handoff block is read from the records instead:** an entry of its slice whose `last:`
block does not carry the run's pinned commit and a `ts` after the child's dispatch is unwalked, and
the caller re-dispatches exactly those. The cap can end a child mid-call, before it writes any
handoff — 5 of 58 measured children ended so, 4 of them with outcomes already recorded — so a missing
handoff never means nothing was done, nor that all was. Split further only to fit that budget —
never as a saving in itself.

**One condition on that, and only at the wall.** Run `bash ~/.claude/usage-snapshot.sh --read` at the
moment of splitting — that script owns the arithmetic; never read its files directly, because a shared
raw read on a machine with several open sessions returns whichever session wrote last. When the tighter window has less left than this batch would plausibly use, **do not open
it**: record the remaining verifications as `blocked` with the reset time as their `reason` and let
the task close. Absent or stale snapshot, or a figure that says there is room, changes nothing — the
rule above stands. This is about the wall, never about cost: narrowing a batch to save money makes
the mission cost *more* for the same crash. What it prevents is the shape of the crash. Children that
die together each deliver their death to the caller's session as a separate turn, every one of those
turns is refused in its own right, and Claude Code re-arms its own wait at most twice in a row before
giving up for that window — one real mission turned a single limit into five refusals in 27 seconds
and then sat idle for 2h19m after the reset.

**Keep verbose output out of the context.** Redirect a full suite run to a file and read back the
tail or a grep, rather than letting the whole dump land in the transcript and be re-read on every
subsequent turn. This is the largest per-child lever, and it applies whether or not anything was
split.

**Each child records outcomes as it goes.** A child writes and commits each `last:` block when it
finishes that verification, using the run's pinned commit — it does not accumulate them to return in
one batch. A child is the most likely thing in the run to be killed, and a killed child that batched
its writes costs the whole slice's record rather than one verification's.

## Prior-selection

Resolve the prior set with the delivery graph:

```bash
python3 .claude/graph/graph.py covers <changed paths…>
```

It returns the verification names whose stored `paths:` intersect the changed paths — the same rule
stated below, evaluated against the index instead of by reading the whole file. **Fall back** to the
manual rule if the script is missing or exits non-zero.

**If the dispatch prompt already carries a `Graph blast:` block for these paths, its `verif` lines
are this query's answer** — use them instead of re-running it. The orchestrator ran `blast` once at
the top level and pasted the pack so it sits in the cached part of this context; the rule is
unchanged, only where the answer comes from. No block, or a block for different paths → query.

The rule it implements: include a prior verification when its stored `paths:` set intersects the
changed-paths list passed by the caller. This task's own verifications always run.

### `smart` has a second stage — rank, walk a budget, record the rest

Intersection alone is not a scope. On a **hub file** it selects nearly everything: one install's three
busiest files pull in 52, 49 and 46 priors out of 316, and every mission lands on one of them. So
`smart` silently equalled `full` exactly where it mattered — and because no rule said what to do next,
real runs improvised the one thing the rules forbid, dropping 38 and 60 priors by judgement with no
record that anything was left unproven.

Order the intersected set, walk it against a budget, and **record what you did not reach**:

1. **Rank by how much the intersection actually says.** A path that pulls in 46 priors is weak
   evidence that any one of them is at risk; a path that pulls in 2 is strong. Count the priors each
   of your intersecting paths appears in — the `paths:` fields in `custom-tests.yaml` are the whole
   input — and rank each prior by its **most specific** matching path, most specific first. A prior
   whose only link to this change is a hub file ranks last.
2. **Then by unproven-ness**: a `fail` or `blocked` prior outranks a passing one at the same
   specificity, and this task's own verifications and the end-state check come before everything.
3. **Walk in that order** until the set is done or the budget is spent (below).
4. **Everything unwalked is recorded `blocked`** with `reason: not reached — <N> priors ranked below
   the budget on <path>, ranked by specificity`. That is the difference between a scope and a silent
   drop: a `blocked` entry is re-raised by `open-deferrals` at the next `/code`, `/fix` or `/pilot`
   Step 0, so nothing disappears. **Never report an unwalked prior as passing, and never omit it.**

**The budget.** Cost is close to **linear in tool calls**, measured at ~$0.035 per turn across
children from 41 to 186 turns — so the bound that matters is the total number of calls, not how they
are divided. Measured per verification: a UX or E2E check costs **~15–20 tool calls** (it drives a
browser step by step), an Integration check **~2–3** through the batched runner. Budget a walk at
**~120 tool calls** and size the set from that mix — roughly 6 UX/E2E checks, or 40 Integration ones,
or any combination that adds up. State the budget and the mix in the tier summary.

**Honouring the budget costs nothing, which is the whole reason it works.** Everything past it is
recorded `blocked` with its reason and re-raised at the next `/code`, `/fix` or `/pilot` Step 0 — so
stopping at the cap defers work, it never abandons it. An agent that overruns a cap does it because
stopping *feels* like leaving something unproven; here it does not, and the ranked order means what
you did walk was the part most likely to be at risk.

**Report `priors: N walked of M selected (cap C)` on the `Tests:` line**, all three numbers, every
time priors were in scope — including when N = M. That line is the only place this reaches the
delivery log, and a cap nobody records is a cap nobody keeps: the sibling rule bounding a fan-out
child's turns had no such field and was exceeded threefold on a real run with nothing noticing, while
the model split, which does have one, has held since it shipped. Nothing here gates and nothing asks
a person — an overrun is legible after the fact, which is the strongest mechanism available and
enough, because the incentive to overrun is already gone.

A run that cannot fit the ranked set into its budget is telling you something true: say so in the
same line, because a corpus where one file anchors 46 checks needs finer `paths:`, not a bigger
budget.

## Carrying a prior forward

Selection decides *which* priors are in scope. This decides which of them still need **executing** —
and it applies to every scope, mattering most under `full`, where the same prior set is otherwise
re-walked once per task and again on every retest.

A prior is **carried** when both hold:

1. its `last.status` is `pass`, and
2. `git diff --name-only <last.commit>..HEAD` intersects none of its stored `paths:`.

Nothing that could break it has changed, so re-running it re-proves the same thing against the same
code. Carry the verdict forward and record the commit range as its evidence.

**Never carried — always execute:**

- the **end-state** verification of the current task (non-negotiable in every scope and every
  retest — see above);
- a prior whose `last.status` is `retired` is neither — it is out of scope, not carried and not walked;
- any prior whose `last.status` is `blocked` or `fail` — an unproven invariant is exactly what a
  re-run exists for;
- any prior with no `last:` block at all (never run), or whose `last.commit` is missing or not an
  ancestor of `HEAD` — an unresolvable range is not a proof;
- every hand-authored flow in `test-commands.md § Regression` — those carry no `paths:`, so nothing
  bounds what could have broken them;
- anything at all when `git` is unavailable or the diff command fails. **The fallback is to
  execute**, never to assume.

**A stale record fails safe, by design.** If a run was killed before it could record an outcome, the
entry still holds the *older* commit it last passed at — so the diff from there reaches everything
that has changed since, and the prior is walked. That is why `last.commit` is the code commit under
test and never a bookkeeping one: it is the left end of this diff, and moving it forward without
re-proving the assertion would silently carry a verdict nobody earned.

**Report carried and walked separately** in the tier summary — `N walked · M carried (unchanged since
<sha7>)`. A carry folded silently into the pass count is indistinguishable from a check that ran,
which is the same blur the `pass`/`blocked` rule exists to prevent one level down. Do **not** rewrite
`last:` for a carried verification: it was not executed, and its recorded commit is what a later carry
measures the next diff from.

## Paid verifications

A verification whose command matches a `PAID_COMMANDS` entry in `.claude/hooks/governed-paths.conf`
spends money outside Claude on every run, so how often it runs in full is a cost decision, not only a
scope one. Carrying applies first: a paid verification whose paths are unchanged is carried and costs
nothing. One that must run follows `test-commands.md § Paid`:

- **Every pass runs its sample form** — the fixed subset plus every case that failed on its last
  full run — including `mode=retest`, so a fix is checked against what broke without re-spending
  the whole set.
- **The full form runs on the pass that would sign off**: every other verification in scope has
  passed and this one's sample passed. Only the full form records `pass`. A full-form failure is
  `fail` with the failing cases named in `reason`, and those cases are what the next sample adds.
- **`last:`** — the full form writes it either way; a sample *failure* writes `fail` with the
  failing cases; a sample *pass* writes nothing, because it proved less than the last full run did.
  Its Evidence line reads `sample: <N> cases pass — full run at sign-off`, never `pass`.
- **A set with no sample form** runs in full, once per task, on the sign-off pass.
- **`paid cap:`** — when `paid-meter.sh` refuses the command, record the verification `blocked`
  with the hook's reason verbatim. It is a budget stop, not a defect: the caller parks the task and
  spends no fix cycle on it, and it never counts toward the repeated-blocker rule or widens a later
  task's scope (`§ Regression scope`) — none of those signals is about the code.

Measured before this rule: one project re-ran a several-hundred-case paid set on every retest and
in every dev iteration, about a hundred full runs in one day — one task's sign-off needs one.

## Regression scope

Only when the caller passes `regression_mode: auto`. A pinned `smart` or `full` is the caller's
decision and binds in both directions — do not re-derive it, do not widen it, do not narrow it.

`auto` is resolved **once per task**, from the paths `<PREFIX>-dev` actually changed. Deciding it
here rather than at the gate is the whole point: at gate time the diff does not exist yet, so any
answer would be a guess about a change nobody had made.

```bash
python3 .claude/graph/graph.py blast <changed paths…>
```

A `Graph blast:` block in the dispatch prompt for these same paths **is** this call's output — read
the owners and verification statuses from it and do not re-run the query.

**`auto` never resolves to `full`.** It resolves to `smart`, and the two risk signals below **add
named priors** to the selected set rather than switching it to the whole corpus. `full` is reachable
only by a person typing `--regression full`, because only a person can accept its price.

This is not a loosening — it is the fix for a measured failure that has now happened twice. Both
triggers are near-permanent in a mature project: one install has 20 fail/blocked entries spanning 34
paths, and one of those paths is the file nearly every mission touches, so *any* change there
escalated the whole 316-entry corpus. A ten-line change on another install resolved to `full` the
same way, and its own scorecard had to report *"resolved to full by the agent, not by you"*. The
signal is real; treating it as "walk everything" is what was wrong.

| Signal | What it adds |
|---|---|
| The changed paths are owned by **more than one skill** — a change crossing ownership boundaries can break what no single domain's checks cover | Every prior owned by each of the other skills **whose own `paths` intersect the diff**. Name the skills |
| Any prior covering those paths has `last.status` of `fail` or `blocked` — the area already holds an unproven invariant | Those specific priors, by name, plus any sharing a path with them. They were already never-carried, so this mostly makes the reason explicit |

Report the result as `smart +<N> (<which signal>)`. If the additions plus the base selection reach
the whole corpus anyway, say so — that is a project telling you its verifications are anchored too
coarsely, and it is a finding, not a scope.

**Fallback ladder**, in order, because the graph is an accelerator and never a gate:
1. `graph.py blast` as above;
2. script missing or non-zero → resolve owners by first match against `PATH_MAP` in
   `<CONFIG_DIR>/hooks/governed-paths.conf`, and apply the same two-part test;
3. neither available → `smart`, saying the derivation was unavailable.

**Never widen when the signal is missing.** A missing accelerator would otherwise silently multiply
the cost of every task, and the reason would read as evidence when it is the absence of evidence.

Report the resolved value **and a one-clause reason** ("touches two owning skills"; "prior check
`<name>` is blocked") back to the caller. Unreported, an escalation looks like the caller's own
choice, and the delivery log records as `user` a decision no user made.

## Interactive fallback — top-level only

When invoked **directly** at top level (a manual test run, not via `<PREFIX>-qa`), this skill may
`AskUserQuestion` once for a genuinely ambiguous piece, use the answer, and continue — **do not**
write the answer back to the yaml (re-infer next run). In the `/code`/`/fix` pipeline this skill
runs inside the `<PREFIX>-qa` subagent and must never ask: resolve deterministically, or report the
verification as blocked in the handoff.
~~~

---

## § tosk-skill/SKILL.md

```markdown
---
name: <PREFIX>-skill
description: Use when work touches directories no existing skill owns, when a concern falls outside any loaded skill's scope, or when a loaded skill lacks domain knowledge for current work
---

# <PREFIX>-skill

Meta-skill for the <PROJECT> skill system. Uses `skill-creator` for all authoring.

## Skill Inventory

Current skill inventory: `references/skill-manifest.md`

## Global Invariants

These rules apply to **every project (`<PREFIX>-*`) skill**. Third-party skills (e.g. `agent-browser`, `sdk-development`) are not project-managed and are excluded. <PREFIX>-skill is the single source of truth.

1. **governed-paths.conf is the single source of truth for path ownership.** When directories are added or moved, update `<CONFIG_DIR>/hooks/governed-paths.conf` — both `skill-guard.sh` and `path-coverage-check.sh` source it automatically. Never edit path patterns in those scripts directly.
2. **Reference files must stay current.** When a domain fact changes (schema, API contract, pattern), update the corresponding reference file before finishing.
3. **No orphaned paths.** Every project directory must be covered by a pattern in `<CONFIG_DIR>/hooks/governed-paths.conf`, owned by exactly one skill.
4. **skill-manifest.md must stay current.** Whenever a skill is added, removed, or renamed, or a reference file is added or removed, update `<PREFIX>-skill/references/skill-manifest.md` before finishing.
5. **References ↔ Reference Sync parity.** `## Reference Sync` must enumerate every file in `## References` — one checklist item per file, no omissions, no extras. When a reference file is added or removed, update both sections in the same edit. **Exception:** static-content skills (`<PREFIX>-debug`, `<PREFIX>-review`) ship references that the project does not author and omit `## Reference Sync` entirely — agents skip them in the Reference Sync step. The exemption is decided by content ownership, not skill name: if such a skill carries a **project-authored** reference (values that drift with the project), it keeps a `## Reference Sync` scoped to exactly those project-authored files — template-shipped references stay out of the checklist.
6. **Reference files must be named for their content domain, not generically.** Use: `api-schema.md`, `design-tokens.md`, `deploy-config.md`, `aws-resources.md`. Avoid: `resources.md`, `notes.md`, `misc.md`, `reference.md`.

## When This Fires

**Path gaps:**
- Code is added in a directory not covered by `governed-paths.conf`
- An existing skill's path ownership needs to grow to cover adjacent directories

**Concern gaps:**
- Work introduces a recurring concern — maintenance, auditing, health checks, dependency management — that no existing skill explicitly handles
- A new technology or process is introduced that requires ongoing expertise not covered by any existing skill's stated domain
- <PREFIX>-dev flags that the work falls outside all loaded skills' scope

**New dependency gate:**
- dependency-guard blocks `pnpm add` / `pip install` commands — assess whether new packages need reference files

**Skill evolution gaps:**
- A loaded skill owns the path but its domain knowledge doesn't cover the current work
- A technology or service within a skill's domain has changed significantly
- A recurring concern within a skill's domain is not yet documented

## Decision: Expand, Evolve, or Create

**Expand** when a new directory is closely related to an existing skill's domain:
- New `src/hooks/` → expand frontend skill
- New `infra/scripts/` → expand deploy skill

**Evolve** when a loaded skill owns the path but lacks domain knowledge:
- New technology within the skill's existing domain → new reference file or inline section (see Evolve path step 1 for criteria)
- Significant change to a covered pattern → update the relevant section or reference

**Create** when it's a genuinely new domain with its own expertise:
- `src/telemetry/` → new observability skill
- `src/jobs/` → new workers skill

## Process

### Skill evolution gap (Evolve path)

1. **Identify the missing knowledge** — name the technology, pattern, or concern.
   Create a **new reference file** when the technology has its own package, its own API surface (components, hooks, config objects), and would need to be found by filename in future tasks. Examples: Framer Motion → `animation-patterns.md`, Recharts → `chart-patterns.md`. Add an **inline section** when it's a utility, plugin, or config option within a framework already covered by a reference file. Examples: Astro plugin → existing `astro-patterns.md`, Tailwind preset → existing `shadcn-conventions.md`.
2. **Confirm with user** — present the proposed addition before authoring
3. **Author with skill-creator** — write new content following existing skill structure
4. **Update SKILL.md** — add References pointer if new reference file was created; add item to Reference Sync checklist
5. **Update skill-manifest.md** — if a new reference file was added

### Path gap or concern gap (Expand or Create path)

1. **Identify the gap** — name the concern or domain; describe the recurring work pattern
2. **Confirm with user** — present proposed skill name + one-line purpose; do not proceed without approval
3. **Author with `skill-creator`** — frontmatter (name, description), `## When to Use`, `## Domain Knowledge`, `## Reference Sync`
4. **Create or expand** — write/update SKILL.md under `<CONFIG_DIR>/skills/<skill-name>/`
5. **Register in the workflow:**
   - `governed-paths.conf` — add path pattern + skill name; both hooks pick it up automatically
   - `<CONFIG_DIR>/skills/<PREFIX>-skill/references/skill-manifest.md` — always
   - `<PREFIX>-dev.md` — only if invoked during implementation
   - `<PREFIX>-qa.md` — only if invoked during review or testing
   - `<PREFIX>-pm.md` — only if invoked during delivery logging or docs
   - `.claude/skills/<name>/SKILL.md` (no prefix, an entry point) — if the skill introduces a new workflow step users invoke directly; `.claude/commands/` only for a project-owned command

## Reference File Lifecycle

Structural changes to reference files (rename, retire, split, add) must be done atomically — all in one edit session. <PREFIX>-skill owns these operations.

**Add:** create file → add to `## References` → add item to `## Reference Sync` → add to `skill-manifest.md`

**Rename:** rename file → update description in `## References` → update item text in `## Reference Sync` → update `skill-manifest.md` → delete old file

**Retire:** delete file → remove from `## References` → remove from `## Reference Sync` → update `skill-manifest.md`

**Split:** create new files → update `## References` (remove old, add new) → update `## Reference Sync` (remove old item, add new items) → update `skill-manifest.md` → delete old file

## Ownership Rules

- Every directory under the project must be owned by exactly one skill (tracked in `governed-paths.conf`, not in individual skill files)
- Config files are owned by the skill whose domain they configure
- `<CONFIG_DIR>/skills/` is owned by this skill (<PREFIX>-skill)
- File-level overrides: a single file within a directory may be claimed by a different skill than the directory owner; note the override in the project file and cross-reference both skills

## Reference Sync

Verify before finishing any <PREFIX>-skill invocation:
- [ ] `references/skill-manifest.md` reflects current `<PREFIX>-*` skill inventory (correct skill names, reference file list, no stale entries) — third-party skills are excluded
- [ ] `governed-paths.conf` patterns match current skill ownership
- [ ] Each `<PREFIX>-*` skill in `skill-manifest.md` has `## References` and `## Reference Sync` in 1:1 parity (same files, no extras, no omissions) — except static-content skills (`<PREFIX>-debug`, `<PREFIX>-review`) which legitimately omit `## Reference Sync`, or scope it to their project-authored references only (see Global Invariant 5)
```

---

## § tosk-docs/SKILL.md

```markdown
---
name: <PREFIX>-docs
description: Keep README.md and docs/workflow.md in sync with <PROJECT> code. Trigger after any change to the API, architecture, data model, or delivery workflow.
---

# <PREFIX>-docs

Owns documentation correctness for `<PROJECT>`. After any significant change, run this skill to verify docs reflect reality.

## File Roles

**`README.md`** — source of truth for setup, usage, commands, and configuration variables.
Structured, concise, and actionable. A developer cloning the repo should be able to run the project using only this file.
Do not put architecture or design decisions here.

**`docs/workflow.md`** — source of truth for the delivery workflow, agent pipeline, and skill system.
Must contain: pipeline diagram, skills table, skill anatomy overview, delivery log format.
Do not put setup commands or config values here.

## When to Update

- `README.md`: when env vars, install steps, or run commands change
- `docs/workflow.md`: when agent pipeline, skills, or hook infrastructure changes
- Both: when the architecture changes significantly

## References
- `references/sync-checklist.md` — when-to-update rules for README.md and docs/workflow.md

## Reference Sync
Verify before finishing any `<PREFIX>-docs` invocation:
- [ ] README.md is structured, concise, and actionable — no architecture content
- [ ] docs/workflow.md is structured, concise, and readable — no setup commands
- [ ] All env vars in README match `.env.example` exactly (if applicable)
- [ ] `references/sync-checklist.md` trigger rules reflect current docs and workflow structure
```

**Also create this reference file when installing `<PREFIX>-docs`:**

`references/sync-checklist.md`:
```markdown
# Sync Checklist — <PREFIX>-docs

## Update `README.md` when:

- [ ] Install command or runtime version changes
- [ ] Dev server command or port changes
- [ ] Environment variable added, removed, or renamed
- [ ] Build or deploy steps change
- [ ] Auth setup steps change

## Update `docs/workflow.md` when:

- [ ] Agent pipeline changes (new agent added, sequence changes)
- [ ] Skill added, removed, or renamed
- [ ] Path→skill table in project file changes
- [ ] Skill gap types or resolution process changes
- [ ] Delivery log format changes
```

---

## § tosk-graph/SKILL.md

**`graph.py` is not inlined here.** Copy `shared/graph.py` from the dev-workflow plugin to
`.claude/graph/graph.py` **verbatim** — it takes no `<PREFIX>` substitution (skill dirs are
glob-discovered), so it stays byte-identical across every project and can be diffed on upgrade.

```markdown
---
name: <PREFIX>-graph
description: Delivery graph for <PROJECT> — the queryable index of what shipped, what covers which paths, what is deployed where, and what is still deferred. Use when a question spans more than one delivery ("what verifies this file", "what has been delivered here", "which deferrals are still open", "which roadmap items relate to these paths"), when the index looks stale or wrong, or when changing anything under `.claude/graph/`.
---

# <PREFIX>-graph

Owns the delivery graph: a typed, provenanced edge index projected from the project's own records.

**The index is derived and disposable.** git, `docs/project-log.md`, `docs/roadmap.md`,
`custom-tests.yaml`, `deploy-config.yaml` and `governed-paths.conf` stay the source of truth;
`graph.py build` discards `edges.jsonl` and reprojects from them. Never hand-edit `edges.jsonl`,
and never record a fact only in the graph — write it to its owning artifact and reproject.

**Every caller states what it does without the graph — and for the three big stores that is `graph unavailable`, not a read.** If `graph.py` is missing, python3 is unavailable, or the command exits non-zero, a caller that was accelerating a bounded read (a `grep` over the log for `=parked`, a `git log`) runs that read; a caller whose only alternative is the whole of `docs/roadmap.md`, `docs/project-log.md` or `custom-tests.yaml` reports `not done — graph unavailable` and moves on, because on a mature install each of those is ~1 MB and a context cannot hold it (measured: 980 KB roadmap, 778 KB log, 295 KB verifications on one project). `python3` is therefore a hard prerequisite, checked at install and upgrade preflight.

## Owned Paths
- `.claude/graph/` — `graph.py` and the schema reference (`edges.jsonl` itself is EXEMPT: machine-generated)

## Commands

```
python3 .claude/graph/graph.py build                      reproject the index (<1s)
python3 .claude/graph/graph.py covers <path>...           verifications whose paths intersect these
python3 .claude/graph/graph.py blast <path>... [--ids <roadmap-id>...]
                                                      owners · verifications+status · deliveries · deferrals ·
                                                      affine or named roadmap items · gates holding them — the
                                                      one pack a task's qa and pm prompts carry inline
python3 .claude/graph/graph.py history <path>             what shipped, was verified, or was reverted here
python3 .claude/graph/graph.py roadmap-open [--for <path>...]   open items + status breakdown; ~match = path-affine;
                                                      a plan's children nested under their umbrella;
                                                      `waiting on <repo>:<id>` = held by a sibling checkout
python3 .claude/graph/graph.py open-deferrals [--with-fail] [<path>...] deferred or blocked, not passing since
python3 .claude/graph/graph.py open-gates             every parking no later decision answered — with what would
                                                      answer it, its age in days, and what it releases
python3 .claude/graph/graph.py item <roadmap-id>      one item's full text — a stub's body read from its commit;
                                                      `<repo>:<id>` reads it from the sibling checkout
python3 .claude/graph/graph.py dependents <roadmap-id>  open items in sibling checkouts that name this id — who
                                                      to signal when it closes
python3 .claude/graph/graph.py compact [--dry-run]    stub every closed roadmap item already committed
python3 .claude/graph/graph.py check-decisions        the newest log entry's `**Decisions:**` terms the store cannot
                                                      read back; exit 1 names each (run by `<PREFIX>-log` step 4)
```

**`compact` is the graph's one write** — it shrinks closed roadmap items to stubs and keeps their
bodies in git; what a stub keeps and why every query answers the same afterwards is in
`references/graph-schema.md § Roadmap stubs`.

**`<repo>:<id>`** in a `**Parent:**` or `**Depends on:**` names an item in the sibling checkout
`../<repo>` — a plan spanning repos. Those reads are read-only and never indexed; a sibling that
is not checked out there makes `build` warn, exactly like a missing local id.

Add `--json` to any query for machine-readable output. Queries rebuild automatically when the
index is missing or behind `HEAD`, so `build` is only needed after a manual artifact edit.

## Read Map

```
SITUATION?
│
├─ Need an answer from the graph        → run the query above; no reading required
├─ Adding/changing an edge or query     → references/graph-schema.md
├─ Reading or changing a roadmap stub   → references/graph-schema.md § Roadmap stubs
├─ A query returns something surprising → references/graph-schema.md § Provenance, then the cited artifact
└─ Index looks stale or corrupt         → `graph.py build`; it is always safe to reproject
```

## References
- `references/graph-schema.md` — node ids, the 12 edge types, which artifact each is projected from, and the provenance contract

## Reference Sync
Verify before finishing any `<PREFIX>-graph` invocation:
- [ ] `references/graph-schema.md` lists every edge type `graph.py` emits, with its source artifact and field
- [ ] Any new query is documented in `## Commands` here and in the schema reference
- [ ] `graph.py` still matches the plugin's `shared/graph.py` (no local drift — fix the plugin instead)
```

**Also create this reference file when installing `<PREFIX>-graph`:**

`references/graph-schema.md`:
~~~markdown
# Delivery graph — schema

One JSON object per line in `.claude/graph/edges.jsonl`. Line 1 is `_meta`
(`version`, `head`, `built`, `edges`); every other line is one edge.

```json
{"e":"COVERS","from":"verif:login-redirects-home","to":"path:app/auth/login.tsx",
 "src":"custom-tests.yaml#login-redirects-home.paths"}
```

## Provenance contract

**Every edge carries a non-empty `src`** naming the artifact and field it was projected from.
An answer cites an edge; the edge cites the file. Nothing is asserted that cannot be traced back
to a record a human can open. An edge without `src` is a bug in the projector.

## Node ids — `<type>:<natural-key>`

| Node | Id | Key from |
|---|---|---|
| Task | `task:<slug>` | delivery-log entry title |
| RoadmapItem | `road:<id>` | roadmap `**Id:**` (falls back to the title slug when absent) |
| Commit | `commit:<sha7>` | git |
| Path | `path:<repo-relative>` | git / `paths:` / `PATH_MAP` pattern |
| Skill | `skill:<PREFIX>-<name>` | `governed-paths.conf` |
| Verification | `verif:<name>` | `custom-tests.yaml` `name` |
| Component | `comp:<name>` | `deploy-config.yaml` |
| Env | `env:<comp>/<env>` | `deploy-config.yaml` |
| Gate | `gate:<gate-name>` | delivery-log `**Decisions:**` |
| Advisory | `adv:<id>` | `vex.yaml` `id` (GHSA / CVE / OSV) |

Ids are exact natural keys that already exist, so there is **no entity-resolution step** and no
model call anywhere in the projector — projection is pure parsing.

## Edges

| Edge | From → To | Props | Projected from |
|---|---|---|---|
| `LANDED_AS` | task → commit | — | log entry hash (several when an entry names several) |
| `TOUCHES` | commit → path | — | one `git log --name-only` pass, filtered to delivery commits |
| `USED` | commit → skill | — | log `**Skills:**` |

**What `USED` is for.** For skills that own files it is largely redundant — `commit -TOUCHES-> path -OWNED_BY-> skill` derives the same answer from git, which cannot be wrong. Its unique value is the **no-file-trace** skills: `<PREFIX>-review` and `<PREFIX>-debug` leave nothing in a diff, so "did this feature need debugging?" exists here and nowhere else. That signal only holds if `**Skills:**` is derived from the session-scoped markers (see `<PREFIX>-log` Process step 3) — a transcript-derived list misses exactly those two, because they load inside subagents.
| `DEPLOYED_TO` | commit → env | `url` | log `**Deployed:**` |
| `DEFERRED` | commit → verif | `accepted_by`, `reason` | log `**UAT-deferred:**` |
| `DECIDED` | task → gate *(sha on `commit`)* | `value`, `by`, `ts` | log `**Decisions:**`, one edge per ` · ` term |
| `ADDRESSES` | task → road | `ts` | log `**Addresses:**` |
| `SUPERSEDES` | commit → commit | — | `git log --grep=^Revert` |
| `COVERS` | verif → path | — | `custom-tests.yaml` `paths:` |
| `VERIFIED` | commit → verif | `status`, `ts`, `reason` | `custom-tests.yaml` `last:` |
| `ASSESSED` | commit → adv | `status`, `justification`, `ts` | `vex.yaml` statement |
| `AFFECTS` | adv → path | `status`, `package`, `addressed`, `mitigated` | `vex.yaml` `sink:` |
| `OWNED_BY` | path-pattern → skill | — | `governed-paths.conf` `PATH_MAP` |
| `HAS_ENV` | comp → env | `url`, `kind` | `deploy-config.yaml` |

**One edge per parking, and the query groups rather than collapses.** `open-gates` closes a parking
with any **newer** non-parked decision on the same name, so a lane that parks the same verdict once
per run keeps one live row per unanswered parking. Taking the newest edge per name instead hid three
of four on a real install — and hiding is the wrong direction, because a claim that reads answered
when it is open is reachable from nowhere. Each row also carries `condition` (what the parking said
would answer it, taken from the text after a **spaced** dash in the provenance — `human-gated`'s own
hyphen is not a boundary; a typed ` -- ` is one) and `age_days`. A parking is recognised by its value's
**leading word**, so `adopt=parked, NOT adoption-ready (human-gated — …)` still lists: comparing the
whole value dropped one such gate from `open-gates` for 23 days beside its own written answer.

**`check-decisions` moves parser failures to write time.** Every past parser bug surfaced only after a
real gate had been dropped for weeks. It round-trips each term of the newest entry through the
projector's own functions and fails on a parking that reads back as none, a condition lost or read as
part of the value, a term with no `=`, or a provenance outside `user|timeout|agent|pilot-auto`
(`human-gated` for a parking). Its one independent input is a deliberately dumber scan for
`<name>=parked` outside parentheses, so a parser regression shows up as a disagreement.

**A VEX statement is edited in place, so it needs no reconcile.** `vex.yaml` holds one record
per advisory and the pass overwrites its `status`, unlike the delivery log, which is append-only and
therefore needs `open-gates` to close a parking with a later decision. So the current status *is* the
answer: `open-advisories` filters, it does not reconcile — and it answers which advisories touch a
file, never how many are open: a statement outlives the upgrade that closed it, so the open count is
`watch.py`'s, taken over what the latest check still finds. `under_investigation` is counted rather
than listed, because an advisory nobody has judged is a reason to run the pass, not a row of work —
and the count is taken from `ASSESSED`, never `AFFECTS`, since an untraced advisory has no `sink:`
to emit an `AFFECTS` edge from.

**`DECIDED` and `ADDRESSES` share the task key on purpose.** A gate and the roadmap items its entry
addresses are only joinable if both edges leave the same node, which is what lets `open-gates` say
what clearing a gate *releases*. Keying `DECIDED` by the commit instead made that join return nothing
for every gate whose entry carried a sha — silently, since an empty join and a gate that releases
nothing look identical. The sha is preserved on the edge's `commit` field, where it is provenance
rather than identity.

`OWNED_BY` stores the **PATH_MAP pattern, not resolved files** — ownership is evaluated
first-match at query time, the same rule the hooks apply, so new files are covered without a rebuild.

## Field precedence

Two fields can describe how a deferral was accepted: `**Decisions:** defer=accept (<how>)` and the
prose in `**UAT-deferred:**`. **`Decisions:` wins** — it is the structured record. The prose scan is
a fallback for entries written before that field existed. Where any two records disagree, the
structured one is authoritative and the other is treated as commentary.

A verification becomes **open work** by either of two routes: a `DEFERRED` edge (the delivery log
formally deferred it), or a latest `VERIFIED` edge with `status: blocked` (a run recorded it as
unproven). A later `pass` closes either route, and so does a later `retired` — the subject is gone, so
no pass can ever arrive — so a verification whose latest `VERIFIED` edge is either is dropped whichever
route it came in by. A bare `fail` is **not** a
route in — a failing verification blocks its own task and is fixed or escalated there, never carried
as standing open work. Both routes produce one row —
`open-deferrals` reports it once, carrying `deferred_at`/`accepted_by` for the first and
`blocked_at`/`reason` for the second. **Blocked belongs in this query:** the vacuous-pass rule makes
`blocked` the honest outcome whenever an assertion never got exercised, and only some of those are
ever also written up as a log deferral — the rest had no standing query at all. `reason` is projected
onto the `VERIFIED` edge precisely so the row renders the trigger that would close it; a bare
`blocked` says nothing about whether the block is transient or structural.

A missing `last:` block means "never run" — never a pass, but also **not open work**: there is no
recorded outcome to act on, and surfacing every never-run entry would bury the ones that have one. A
`pass` is the only *walked* outcome that closes either route, which is why a vacuous observation must be
recorded as `blocked` (see `<PREFIX>-test` § Record the outcome): a pass on a check that never
exercised its assertion removes it from this query for good.

## Rebuild semantics

`build` always reprojects in full. There is deliberately no incremental mode: a full build is
under a second on a 200-entry log, and an append path would leave deleted verifications and
retired path patterns lingering in the index.

## Tolerated input variation

The log parser accepts entry headings that predate the current format — missing `HH:MM`, several
hashes joined by `+` or `,`, and non-commit placeholders such as `uncommit`. An entry with no
usable sha still contributes its `ADDRESSES` edge; commit-keyed edges need a commit.
`custom-tests.yaml` `paths:` is read in both the block-list and inline-flow-list forms.

## Roadmap stubs

`compact` shrinks a closed item — status `done`, `closed`, `removed`, `resolved`, `cancelled` or
`shipped`, the same set that makes `roadmap-open` drop it — to its `### ` heading plus one line:
`**Id:**`, `**Status:**` (up to its first ` — `), `**Priority:**`, `**Parent:**`, `**Depends on:**`,
`**Category:**`, then `**Body:** <commit>`. Those are every field the projector reads from a
roadmap item, so ids still resolve for `**Addresses:**`, `**Parent:**` and `**Depends on:**`, and a
plan still nests. Before writing, `compact` parses the file both ways and compares each item's id,
title, section, status, priority, parent and dependencies; any difference and it writes nothing.

An item is stubbed only when its text matches `HEAD` exactly, so `**Body:**` always names a commit
holding the final closed body — an item closed in the working copy waits for the next run. An item
that already carries `**Body:**` is left alone, so a second run changes nothing. `item <id>` reads
the body back from that commit and prints the one item.
~~~
