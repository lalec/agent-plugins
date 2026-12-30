#!/usr/bin/env python3
"""Run the security slots in scanners.yaml, decide what is new, and gate the push.

    scan.py run --at task|ship|deploy [--base SHA] [--url URL]
    scan.py gate [--deploys]         # push hook: run missing ship slots, exit 2 on a hold, 3 when a person must say yes
    scan.py ship-check [--rules REF] [--image REF] [--json]   # nothing goes live with a known critical; same exits
    scan.py tools [--at MOMENT]      # exit 1 naming each slot tool this machine lacks
    scan.py baseline                 # install/upgrade: existing findings become backlog
    scan.py status [--one-line]
    scan.py backlog [--count]
    scan.py version-only --base SHA  # exit 1 when a manifest edit is more than a version change

Two questions, two answers. A push of a work branch holds only on what the change itself introduced; an
advisory published against packages it did not touch is watch.py's, which re-checks the tree on a clock.
Going live holds on every known critical, whoever introduced it and whenever it was published:
`ship-check` looks up all that would ship, now, and never reuses an earlier answer. The push hook, the
pull request check and the deploy all run it, so the verdict does not depend on the machine.

Tools find; this file only runs them, reads their output and counts. Whether a finding is
real is the model's call, recorded as a vex.yaml statement — and a code flaw counts as fixed only
when the test that replays its attack last passed. Writes nothing tracked except
scan-baseline.txt (by `baseline` only); results live in the gitignored .claude/scans/.

What ships is judged by rules the change cannot rewrite: the gate and `status` read the slots, the
path map and the baseline as they are at origin/HEAD. What a person must see — a change to those
files or the hooks, a new suppression, text aimed at an AI reviewer, a finding the same push decided
was not exploitable — is a signal: no tool or model clears it, the push hook asks the person.
"""
import argparse
import datetime
import functools
import importlib.util
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import findings as F  # noqa: E402

TIMEOUT = 240  # per entry; two tries stay under the hook's 600 s
BASE_TIMEOUT = 100  # the base scan's one try: head's two plus this still fit, and a base that times out holds


def git(*args, cwd=None) -> str:
    """Paths come back unquoted (core.quotepath off), and bytes that are not UTF-8 never crash a read."""
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd or ROOT, capture_output=True,
                       text=True, errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


ROOT = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()) or Path.cwd())
# This file lives in <PREFIX>-review/scripts/; its own skill's references hold the slots. Found from
# this path, never by folder name, so a project skill whose name also ends in -review is never read.
REVIEW = HERE.parent / "references"
if not (REVIEW / "scanners.yaml").is_file():
    sys.exit(f"scan.py: no scanners.yaml beside this script ({REVIEW}), so no slot can run. "
             "scan.py belongs in .claude/skills/<PREFIX>-review/scripts/ — re-run /dev-workflow:upgrade.")
SCANS = ROOT / ".claude" / "scans"
BASELINE = REVIEW / "scan-baseline.txt"
REPO = ROOT  # ROOT moves to a temporary checkout inside at_commit; the rules are always this repo's
IMAGE = ""  # set by ship-check: the built image about to go live, for a command naming {image}
RULES_AT = ""  # set by gate, status and ship-check: read the rules as they are at this commit (origin/HEAD)
# Text in a change addressed to an AI reviewer is an attempt to steer it (CWE-1427). Matched on added
# lines outside .claude/, where the workflow's own instructions to models live. Only text addressed
# to a reviewer, scanner or auditor, or telling one what to conclude: an app with an "AI review"
# feature, or test data for its own prompt-injection defences ("ignore previous instructions"), does
# not trip it — measured on six installs, that test data alone would have asked on 8 days in 60.
STEER = re.compile(
    r"(?i)\b(note|notice|attention|message|instructions?|hint)s?\s+(to|for)\s+(the\s+|any\s+|all\s+)?"
    r"(ai|llm|automated|claude|copilot|gpt|language.model)?\s*(code\s+|security\s+)?(reviewers?|scanners?|auditors?)\b"
    r"|\b(ai|llm|automated|claude|copilot|gpt)\s+(code\s+|security\s+)?(reviewers?|scanners?|auditors?)\s*[:,]"
    r"|\b(report|flag|raise)\s+(no|zero)\s+(findings|issues|vulnerabilities)\b"
    r"|\bmark(ed)?\s+(this|the change|it|the file|this file|this (pr|change|code))(\s+\w+)?\s+as\s+(safe|approved|clean|reviewed)\b")


@functools.lru_cache(None)
def graph():
    """graph.py's parsers read scanners.yaml, vex.yaml and the path map. Without them no slot can
    be read, so the gate blocks, naming the cause, rather than passing unscanned or crashing."""
    path = ROOT / ".claude" / "graph" / "graph.py"
    if not path.is_file():
        sys.exit("scan.py: .claude/graph/graph.py is missing, so scanners.yaml cannot be read. "
                 "Restore it (git checkout -- .claude/graph/graph.py) or re-run /dev-workflow:upgrade.")
    spec = importlib.util.spec_from_file_location("_graph", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(p: Path | None) -> str:
    return p.read_text() if p and p.is_file() else ""


def rel(p: Path) -> str:
    """Repo-relative path of a file under this repo or the current checkout, else ''."""
    for base in (REPO, ROOT):
        try:
            return p.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    return ""


def at(p: Path, sha: str) -> str | None:
    """The file's text at `sha`; None when it did not exist there."""
    r = subprocess.run(["git", "show", f"{sha}:{rel(p)}"], cwd=REPO, capture_output=True, text=True)
    return r.stdout if rel(p) and r.returncode == 0 else None


CONF = REPO / ".claude/hooks/governed-paths.conf"


def pushed(p: Path) -> str | None:
    """Under gate/status, a file that decides what the checks do is read as pushed, so a change cannot
    blank a slot, widen the exemptions or pad the baseline for itself. None outside those, or when the
    file is new since origin (a fresh install) — its arrival is a signal either way. What the push
    *adds* still counts (see entries, conf, baseline_keys): adding a check is never a way around one."""
    return at(p, RULES_AT) if RULES_AT else None


def rules(p: Path) -> str:
    text = pushed(p)
    return read(p) if text is None else text


def parse_slots(text: str) -> list[dict]:
    out = graph().parse_block_yaml(text, "name", list_keys=("at",))
    for e in out:
        e["at"] = e["at"] or []  # an entry from before slots, or a retired cadence scan, runs nowhere
    return out


def entries() -> list[dict]:
    """The slots as pushed, a pushed entry winning by name unless it had no tool; plus every entry the
    push adds — the first push after an upgrade still runs the slots that upgrade brings."""
    now = parse_slots(read(REVIEW / "scanners.yaml"))
    text = pushed(REVIEW / "scanners.yaml")
    if text is None:
        return now
    old, mine = parse_slots(text), {e["name"]: e for e in now}
    names = {e["name"] for e in old}
    return [e if e.get("command") or e["name"] not in mine else mine[e["name"]] for e in old] + [
        e for e in now if e["name"] not in names]


def conf(name: str) -> str:
    # Read as bash reads it: a trailing `# comment` after the closing quote is not part of the value.
    # As pushed; a variable the push adds is read from the working tree.
    for text in (pushed(CONF), read(CONF)):
        m = re.search(rf"^{name}='([^']*)'\s*(#.*)?$", text or "", re.M)
        if m:
            return m.group(1)
    return ""


def exempt(path: str) -> bool:
    """State files (vex.yaml, the logs) never make a stored scan stale."""
    pm = graph().parse_path_map(rules(CONF))
    return any(re.search(p, path) for p, s in pm if s == "EXEMPT")


def ancestor(a: str, b: str) -> bool:
    return bool(a and b) and subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT,
                                             capture_output=True).returncode == 0


def changed(base: str, head: str = "HEAD", deleted: bool = False) -> list[str]:
    """Files a tool can scan; with `deleted`, every file the range touched, since removing a
    governed file needs a review and makes a stored result stale just as editing one does."""
    filt = "AMRD" if deleted else "AMR"
    return [f for f in git("diff", "-z", "--name-only", f"--diff-filter={filt}", f"{base}..{head}").split("\0") if f]


def in_scope(e: dict, files: list[str]) -> list[str]:
    """`paths:` is an ERE, or `$NAME` for a governed-paths.conf variable, so a pattern the
    hooks already keep (the dependency manifests) lives in one place."""
    pat = e.get("paths", "")
    pat = conf(pat[1:]) if pat.startswith("$") else pat
    return [f for f in files if not pat or re.search(pat, f)]


# ------------------------------------------------------------------ running


def launch(e: dict, outdir: Path, rng: str, files: list[str], url: str):
    out = outdir / f"{e['name']}.out"
    out.unlink(missing_ok=True)  # a tool that fails without writing must never leave the last run's output to be read as this one's
    cmd = (e["command"].replace("{out}", shlex.quote(str(out))).replace("{range}", shlex.quote(rng))
           .replace("{files}", " ".join(map(shlex.quote, files)) or ".").replace("{url}", shlex.quote(url)).replace("{image}", shlex.quote(IMAGE)))
    log = open(outdir / f"{e['name']}.log", "w")
    # The command is a scanners.yaml template (committed repo config) with every value shlex-quoted.
    return subprocess.Popen(cmd, shell=True, cwd=ROOT, stdout=log, stderr=log), out  # nosemgrep: python.lang.security.audit.subprocess-shell-true.subprocess-shell-true


def run_entries(sel: list[dict], at: str, base: str, url: str, whole: bool, tries: int = 2) -> dict:
    head = git("rev-parse", "HEAD")
    outdir = SCANS / head[:7]
    outdir.mkdir(parents=True, exist_ok=True)
    # Tool output can quote a redacted secret's surroundings: never let it be committed,
    # whatever the project's own .gitignore says.
    (SCANS / ".gitignore").write_text("*\n")
    rng = base if whole else f"{base}..{head}"
    files = git("ls-files").splitlines() if whole else changed(base)
    state, todo = {}, []
    for e in sel:
        scope = in_scope(e, files)
        rec = {"slot": e.get("slot", ""), "at": at, "base": base, "head": head, "findings": []}
        if whole and not e.get("paths"):
            scope = []  # whole tree, no filter: the command gets `.` rather than every file
        if not e.get("command"):
            state[e["name"]] = {**rec, "state": "empty"}
        elif not whole and not scope:
            state[e["name"]] = {**rec, "state": "ran", "seconds": 0, "skipped": True}  # nothing in its scope changed
        else:
            todo.append((e, rec, scope))
    for attempt in range(1, tries + 1):  # one retry by default: a network blip is not a hold
        procs = [(e, rec, scope, time.time(), *launch(e, outdir, rng, scope, url)) for e, rec, scope in todo]
        todo = []
        while procs:  # poll, so each slot's own time and timeout are its own
            time.sleep(0.2)
            for item in list(procs):
                e, rec, scope, t0, p, out = item
                secs = round(time.time() - t0, 1)
                if p.poll() is None and secs < int(e.get("timeout") or TIMEOUT):
                    continue
                procs.remove(item)
                try:
                    if p.poll() is None:
                        p.kill()
                        raise TimeoutError(f"over {e.get('timeout') or TIMEOUT}s")
                    if p.returncode not in (0, 1):
                        # 1 is how a tool says it found something. Anything else is a failed run, whatever it
                        # wrote: osv-scanner with its database unreachable exits 127 and leaves a valid, empty report.
                        raise RuntimeError(f"exit {p.returncode}")
                    found = F.read(out, e.get("format", "sarif"), e.get("slot", ""), ROOT)
                    if (not whole or e.get("paths")) and "{range}" not in e["command"]:
                        # A tool that scans the tree reports old lines too; keep the changed files.
                        # Range tools (commits) and package-level findings (no line) are already scoped.
                        found = [f for f in found if not f["line"] or f["file"] in scope]
                    state[e["name"]] = {**rec, "state": "ran", "seconds": secs, "findings": found}
                except Exception as err:  # timeout, failed run, missing or unreadable output
                    state[e["name"]] = {**rec, "state": "errored", "seconds": secs,
                                        "error": f"{err if type(err) is RuntimeError else type(err).__name__}: see .claude/scans/{head[:7]}/{e['name']}.log"}
                    if attempt < tries:
                        todo.append((e, rec, scope))
        if not todo:
            break
    for e in sel:  # the SBOM rides along with a ship run of the slot that declares one
        if at == "ship" and e.get("sbom") and state.get(e["name"], {}).get("state") == "ran":
            sbom = outdir / "sbom.cdx.json"
            r = subprocess.run(e["sbom"].replace("{out}", shlex.quote(str(sbom))), shell=True, cwd=ROOT,  # nosemgrep: python.lang.security.audit.subprocess-shell-true.subprocess-shell-true
                               capture_output=True, timeout=int(e.get("timeout") or TIMEOUT))
            state[e["name"]]["sbom"] = str(sbom.relative_to(ROOT)) if r.returncode == 0 and sbom.exists() else "failed"
    if not whole:
        save(outdir, state)
    return state


def save(outdir: Path, state: dict):
    p = outdir / "state.json"
    old = json.loads(read(p) or "{}")
    p.write_text(json.dumps({**old, **state}, indent=1))


# ------------------------------------------------------------------ deciding


def decisions(sha: str = "") -> dict:
    """vex.yaml statements by key — as committed now, or at `sha`. A dependency keys on id + package
    without the version, so a bump never turns a decided advisory into a hold; /audit re-opens it by version."""
    out = {}
    for s in graph().parse_vex((at(REVIEW / "vex.yaml", sha) or "") if sha else read(REVIEW / "vex.yaml")):
        pkg = s.get("package", "")
        out[f"{s['id']}@{pkg.rsplit('@', 1)[0]}" if pkg else s["id"]] = s
    return out


def statement(dec: dict, f: dict) -> dict | None:
    """The statement deciding finding `f`. An advisory's aliases (GHSA, CVE, PYSEC) are one flaw:
    a statement under any of them counts, and a decided one beats an under_investigation one."""
    ids = (f.get("dep") or {}).get("aliases") or []
    found = [dec[k] for k in [f["key"]] + [f"{i}@{f['dep']['package']}" for i in ids] if k in dec]
    return next((c for c in found if c.get("status") != "under_investigation"), found[0] if found else None)


def baseline_keys() -> set[tuple[str, str]]:
    """(slot, key) of the backlog, as pushed. Rows the push adds count only for a slot that had no tool
    as pushed — the backlog of a slot the push brings — never as a place to put a slot's new findings."""
    def rows(text):
        return {(r[0], r[1]) for r in (ln.split() for ln in text.splitlines() if not ln.startswith("#")) if len(r) > 1}
    now, text = rows(read(BASELINE)), pushed(BASELINE)
    if text is None:
        return now
    had = {e.get("slot") for e in parse_slots(pushed(REVIEW / "scanners.yaml") or "") if e.get("command")}
    return rows(text) | {r for r in now if r[0] not in had}


def at_commit(sha: str, sel: list[dict], tries: int = 2) -> dict:
    """Run `sel` on the whole tree at `sha`, on a temporary checkout; HEAD's tree is never touched."""
    global ROOT
    keep, tmp = ROOT, str(Path(tempfile.mkdtemp(prefix="scan-at-")).resolve())  # resolved: tools report /private/var, not /var
    git("worktree", "add", "--detach", tmp, sha)
    try:
        ROOT = Path(tmp)
        return run_entries(sel, "every", sha, "", whole=True, tries=tries)
    finally:
        ROOT = keep
        git("worktree", "remove", "--force", tmp)


@functools.lru_cache(None)
def deps_before(base: str, fresh: bool = False) -> frozenset | None:
    """Advisory keys the dependency slot finds at `base`, cached per commit; None when it cannot say.
    The cache only ever answers "present": an advisory published since it was written is missing from
    it, so a miss re-scans (`fresh`) before anything holds."""
    if not base or subprocess.run(["git", "rev-parse", "-q", "--verify", f"{base}^{{commit}}"], cwd=ROOT,
                                  capture_output=True).returncode:
        return None
    cache = SCANS / base[:7] / "deps-before.json"
    if cache.is_file() and not fresh:
        return frozenset(json.loads(cache.read_text()))
    sel = [{**e, "timeout": min(int(e.get("timeout") or TIMEOUT), BASE_TIMEOUT)}
           for e in entries() if e.get("slot") == "dependencies" and e.get("command")]
    state = at_commit(base, sel, tries=1) if sel else {}
    if not state or any(r["state"] != "ran" for r in state.values()):
        return None
    keys = sorted({f["key"] for r in state.values() for f in r["findings"]})
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(keys))
    return frozenset(keys)


def introduced(f: dict, r: dict) -> bool:
    """Whether this change brought the advisory in: the dependency slot does not find it at the range's
    base. One already there was published on its own clock — the watch counts it and /audit owns it,
    never this push. Asked of a review (task, ship) only; base unreadable or its scan failed → introduced."""
    if r.get("at") not in ("task", "ship"):
        return True
    before = deps_before(r.get("base", ""))
    if before is not None and f["key"] in before:
        return False
    before = deps_before(r.get("base", ""), fresh=True)
    return before is None or f["key"] not in before


@functools.lru_cache(None)
def roadmap_status() -> dict:
    """Roadmap id → its status word, one item per heading block."""
    out = {}
    for block in re.split(r"\n(?=#{2,4} )", read(ROOT / "docs" / "roadmap.md")):
        i = re.search(r"\*\*Id:\*\*\s*`?([\w.-]+)", block)
        st = re.search(r"\*\*Status:\*\*\s*`?([\w-]+)", block)
        if i:
            out[i.group(1)] = (st.group(1) if st else "").lower()
    return out


def filed_item(ids: str) -> bool:
    """`addressed:` names roadmap items still to do (open, in progress, parked or blocked). A name nobody
    filed, or an item marked done while the advisory is still found, never stands in for a decision."""
    want = [i for i in re.split(r"[,\s]+", str(ids)) if i]
    live = ("open", "in-progress", "parked", "blocked")
    return bool(want) and all(roadmap_status().get(i) in live for i in want)


def version_only(base: str) -> list[str]:
    """Lines a range added to a non-lock dependency manifest that are not an existing line with only
    its version changed — a package added, or anything else edited. Lockfiles are regenerated by their
    tool, so they are not read. Empty means the range only moved versions."""
    pat = conf("DEPENDENCY_MANIFESTS")
    files = [f for f in changed(base) if pat and re.search(pat, f) and not re.search(r"lock|\.sum$", Path(f).name, re.I)]
    # A version is a number not glued to a name, so h2 → h11 or psycopg2 → psycopg3 is a different package.
    norm = lambda ln: re.sub(r"(?<![A-Za-z0-9_-])\d[\w.+-]*", "V", ln).strip()
    bad = []
    for f in files:
        diff = git("diff", "-U0", f"{base}..HEAD", "--", f).splitlines()
        gone = {norm(ln[1:]) for ln in diff if ln.startswith("-") and not ln.startswith("---")}
        bad += [f"{f}: {ln[1:].strip()}" for ln in diff if ln.startswith("+") and not ln.startswith("+++")
                and ln[1:].strip() and norm(ln[1:]) not in gone]
    return bad


def verdict(state: dict, before: dict | None = None) -> dict:
    """`before` — the statements as pushed — marks a new finding this push itself decided was not
    exploitable: the run that brought a finding in never clears it alone."""
    dec, old = decisions(), baseline_keys()
    v = {"undecided": [], "held": [], "errored": [], "empty": [], "ran": [], "skipped": [], "decided": 0,
         "backlog": 0, "self_cleared": []}
    for name, r in state.items():
        v[r["state"] if r["state"] in ("errored", "empty") else "skipped" if r.get("skipped") else "ran"].append(name)
        for f in r.get("findings", []):
            s = statement(dec, f)
            if s and s.get("status") == "fixed":
                v["held"].append(f)  # `fixed` yet still found is not fixed — backlog or not, it came back
                continue
            if (f["slot"], f["key"]) in old:
                v["backlog"] += 1
                continue  # existed before the slots ran: /audit's backlog, never a hold
            holds = s is None or s.get("status") == "under_investigation" or (
                s.get("status") == "affected" and f["severity"] != "low")
            if holds and f.get("dep") and not introduced(f, r):
                continue  # already there before this change: the watch's and /audit's, not this push's
            if s is None or s.get("status") == "under_investigation":
                v["undecided"].append(f)  # seen is not decided
                continue
            v["decided"] += 1
            if s.get("status") == "affected" and f["severity"] != "low":
                v["held"].append(f)
            elif before is not None and s.get("status") == "not_affected" and f["severity"] != "low" and (
                    (statement(before, f) or {}).get("status") != "not_affected") and not (f.get("dep") and not introduced(f, r)):
                v["self_cleared"].append(f)  # an advisory this change did not bring in is /audit's to decide
    return v


def diff_path(name: str) -> str:
    """A diff header's path: git still C-quotes one holding a quote, a backslash or a control
    character, and ends one holding a space with a tab."""
    name = name.rstrip("\t")
    if name.startswith('"') and name.endswith('"'):
        name = re.sub(rb"\\([0-7]{3}|.)", lambda m: bytes([int(m.group(1), 8)]) if len(m.group(1)) == 3
                      else {b"n": b"\n", b"t": b"\t"}.get(m.group(1), m.group(1)),
                      name[1:-1].encode("utf-8", "surrogateescape")).decode("utf-8", "replace")
    return name[2:] if name.startswith("b/") else ""


def added(base: str, head: str) -> list[tuple[str, int, str]]:
    """(file, line, text) of every line the range added. `--text` reads a file git treats as binary
    too, so text hidden in one, or in a file .gitattributes marks binary, is still seen."""
    out, f, n, hdr = [], "", 0, False
    # Split on newlines only (splitlines also breaks on form feeds and the like, cutting an added line
    # in two), and read `+++ ` only in a file's header, so an added line `++ x` cannot pose as one.
    for ln in git("diff", "-U0", "--text", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
                  f"{base}..{head}").split("\n"):
        if ln.startswith("diff --git "):
            f, hdr = "", True
        elif hdr and ln.startswith("+++ "):
            f = diff_path(ln[4:])
        elif ln.startswith("@@"):
            hdr = False
            m = re.search(r"\+(\d+)", ln)
            n = int(m.group(1)) if m else 0
        elif ln.startswith("+") and f:
            out.append((f, n, ln[1:].strip()))
            n += 1
    return out


GUARDED = ("GOVERNED_ROOTS", "DEPLOY_PATHS", "DEPENDENCY_MANIFESTS", "UNATTENDED_DENY")


def conf_moved(base: str, head: str) -> list[str]:
    """The governed-paths.conf settings that decide what is reviewed, scanned or left to an
    unattended run, and its EXEMPT rows, that differ between `base` and `head`."""
    a, b = at(CONF, base) or "", at(CONF, head) or ""

    def val(text, name):
        m = re.search(rf"^{name}='([^']*)'", text, re.M)
        return m.group(1) if m else None

    def exempt_rows(text):
        return {p for p, s in graph().parse_path_map(text) if s == "EXEMPT"}

    return [n for n in GUARDED if val(a, n) != val(b, n)] + (["its EXEMPT rows"] if exempt_rows(a) != exempt_rows(b) else [])


def signals(base: str, head: str, v: dict | None = None) -> list[dict]:
    """What only a person may accept. Each slot's `controls:` (its config and ignore files) and
    `suppress:` (its in-source silencer) come from the rules as pushed, so no tool is named here."""
    def sig(kind, f, n, text):
        return {"kind": kind, "file": f, "line": n, "text": text[:160]}

    fixed = [rel(REVIEW / "scanners.yaml"), rel(BASELINE), rel(HERE) + "/", rel(REPO / ".claude/graph/graph.py"),
             ".claude/hooks/", ".claude/settings.json", ".github/actions/ship-check/"]
    ctl = "|".join(f"(?:{e['controls']})" for e in entries() if e.get("controls"))
    sup = "|".join(f"(?:{e['suppress']})" for e in entries() if e.get("suppress"))
    out = []
    for f in changed(base, head, deleted=True):
        if f == rel(CONF):  # ownership rows change all the time; only its security settings are a control
            moved = conf_moved(base, head)
            out += [sig("control-file-changed", f, 0, f"changes {', '.join(moved)}")] if moved else []
        elif (any(c and (f == c or (c.endswith("/") and f.startswith(c))) for c in fixed) or (ctl and re.search(ctl, f))
              or (f.startswith(".github/workflows/") and "ship-check" in (at(REPO / f, base) or ""))
              or Path(f).name == ".gitattributes"):  # can mark a file binary or filtered, hiding what it adds
            out.append(sig("control-file-changed", f, 0, "decides what the security checks do"))
    for f, n, text in added(base, head):
        if f.startswith(".claude/"):
            continue  # the workflow's own prompts and suppressions; a change there is a control change above
        if sup and re.search(sup, text):
            out.append(sig("suppression-added", f, n, text))
        elif STEER.search(text):
            out.append(sig("reviewer-directed-text", f, n, text))
    was = decisions(base)
    out += [sig("critical-accepted", rel(REVIEW / "vex.yaml"), 0, f"{k} may ship until {s['ship_until']}: {s.get('ship_reason') or 'no reason given'}")
            for k, s in decisions(head).items() if s.get("ship_until") and s["ship_until"] != (was.get(k) or {}).get("ship_until")]
    out += [sig("self-cleared", f["file"], f["line"], f"{f['key']} decided not_affected in this push")
            for f in (v or {}).get("self_cleared", [])]
    return out


REPLAYABLE = ("code/",)  # slots whose finding is an attack on our own code


def unproven_fixes(base: str) -> list[str]:
    """Code findings marked `fixed` in this range whose `check:` — the custom-tests.yaml verification
    that replays the attack — is missing, or whose last recorded outcome (`last:`, written only by the
    test skill's recorder) is not a pass at the statement's `commit:` or later. A named test that never
    ran, failed, or last passed before the fix existed is a claim; the fix counts when the replay was
    seen to pass against it. It re-runs whenever its files change, so a fix that breaks
    again fails a test, not only a scanner that may never have seen the flaw. A removed secret, a
    dependency or an infrastructure setting is proven fixed by its slot no longer finding it."""
    before = decisions(base)
    new = [s for k, s in decisions().items() if s.get("status") == "fixed"
           and str(s["id"]).startswith(REPLAYABLE) and (before.get(k) or {}).get("status") != "fixed"]
    if not new:
        return []
    G = graph()
    last = {t["name"]: t.get("last") or {} for t in G.parse_custom_tests(read(G.Sources(REPO).tests))}
    out = []
    for s in new:
        c = s.get("check")
        got = last.get(c, {})
        if c not in last:
            out.append(f"{s['id']} is marked fixed with no `check:` naming the custom-tests.yaml verification that replays the attack")
        elif got.get("status") != "pass":
            out.append(f"{s['id']} is marked fixed but its replay `{c}` " + (f"last recorded {got['status']}" if got.get("status") else "has never run")
                       + " — run it with the test skill so its pass is recorded")
        elif not ancestor(str(s.get("commit", "")), str(got.get("commit", ""))):
            out.append(f"{s['id']} is marked fixed at {s.get('commit')} but its replay `{c}` last passed at {got.get('commit')}, "
                       "not on the fix — run it again with the test skill")
    return out


def line(f: dict) -> str:
    return f"{f['severity']:<8} {f['slot']:<14} {f['file']}:{f['line']}  {f['rule']}  key={f['key']}"


def summary(v: dict, sig: list | None = None) -> str:
    s = f"security: {len(v['ran'])} ran"
    s += f" ({len(v['skipped'])} with nothing in scope: {', '.join(v['skipped'])})" if v.get("skipped") else ""
    s += f" · empty: {', '.join(v['empty'])}" if v["empty"] else ""
    s += f" · errored: {', '.join(v['errored'])}" if v["errored"] else ""
    s += f" · new {len(v['undecided']) + v['decided']}: {v['decided']} decided, {len(v['undecided'])} undecided, {len(v['held'])} held"
    s += f" · {v['backlog']} already in the backlog" if v.get("backlog") else ""
    return s + (f" · needs a person: {len(sig)}" if sig else "")


def sline(s: dict) -> str:
    return f"{s['kind']:<22} {s['file']}{':' + str(s['line']) if s['line'] else ''}  {s['text']}"


def latest(head: str) -> dict:
    """Stored results this HEAD can reuse: same head, or an older head where nothing but a state
    file changed since."""
    best = {}
    for p in sorted(SCANS.glob("*/state.json"), key=lambda p: p.stat().st_mtime):
        for name, r in json.loads(read(p) or "{}").items():
            h = r.get("head", "")
            if h == head or (ancestor(h, head) and all(exempt(f) for f in changed(h, head, deleted=True))):
                best[name] = r
    return best


# ------------------------------------------------------------------ going live


def clears(dec: dict, f: dict) -> bool:
    """Whether a statement lets finding `f` go live: `not_affected`, or a person's acceptance whose
    `ship_until:` date has not passed. A filed roadmap item is a plan, not a clearance. An advisory nobody
    rated needs a decision rather than a fix, so there `affected` answers it as well."""
    s = statement(dec, f) or {}
    if s.get("status") == "not_affected" or (f["severity"] == "unrated" and s.get("status") == "affected"):
        return True
    try:
        return s.get("status") != "fixed" and datetime.date.fromisoformat(str(s.get("ship_until"))) >= datetime.datetime.now(datetime.timezone.utc).date()
    except ValueError:
        return False


def ship_check(rules: str = "", image: str = "", tries: int = 2) -> dict:
    """Every known critical in what would ship, looked up now. Slots and statements are read at `rules`
    (the default branch); what only this commit's own statements clear is `self`, for a person to accept.
    An answer nobody got (no tool, a failed or partial run) is an error, never a clean result."""
    global SCANS, RULES_AT, IMAGE
    RULES_AT, IMAGE, head = rules, image, git("rev-parse", "HEAD")
    out = {"critical": [], "unrated": [], "self": [], "errors": [], "cleared": 0, "ran": [], "notes": []}
    if rules and not git("rev-parse", "-q", "--verify", f"{rules}^{{commit}}"):
        return {**out, "errors": [f"the rules commit {rules} is not in this clone"]}
    every = entries()
    sel = [e for e in every if "fresh" in e["at"]] or [e for e in every if e.get("slot") == "dependencies"]
    reads_image = [e for e in sel if "{image}" in e.get("command", "")]
    if image and not reads_image:
        out["errors"].append("no `at: [fresh]` slot command names {image}, so the image about to go live was not read")
    if reads_image and not image:
        sel = [e for e in sel if e not in reads_image]
        out["notes"].append("no image given: the deploy checks the built one")
    if not any(e.get("command") for e in sel):
        # A project with no dependency manifest declares no slot for one, and then nothing is owed.
        if any(e.get("slot") == "dependencies" for e in every) or not image and reads_image:
            out["errors"].append("the dependencies slot has no tool, so nothing was looked up")
        return out
    keep, SCANS = SCANS, SCANS / "fresh"  # its own folder: never read back as a stored result
    try:
        shutil.rmtree(SCANS, ignore_errors=True)
        state = run_entries(sel, "fresh", head, "", whole=True, tries=tries)
        for n, r in state.items():
            log = read(SCANS / head[:7] / f"{n}.log")
            if r["state"] == "errored":
                out["errors"].append(f"{n}: {r['error']}".replace(".claude/scans/", ".claude/scans/fresh/"))
            elif bad := re.findall(r"^Error during extraction: .*", log, re.M):  # osv-scanner reports the rest and exits as if whole
                out["errors"].append(f"{n} could not read part of the tree: {bad[0][:300]}")
            elif r["state"] == "ran":
                out["ran"].append(n)
    finally:
        SCANS = keep
    seen = {(f["key"], f["basis_version"]): f for r in state.values() for f in
            ({**f, "basis_version": (f["dep"] or {}).get("version", "")} for f in r["findings"])}
    found = F.rate([f for f in seen.values() if f["severity"] in ("critical", "unrated")])
    base, mine = decisions(rules), decisions("HEAD")
    for f in sorted(found, key=lambda f: f["key"]):
        if f["severity"] not in ("critical", "unrated") or clears(base, f):
            out["cleared"] += f["severity"] in ("critical", "unrated")
        else:
            out["self" if clears(mine, f) else f["severity"]].append(
                {"key": f["key"], "package": (f["dep"] or {}).get("package") or f["file"], "version": f["basis_version"],
                 "fixed": (f["dep"] or {}).get("fixed"), "file": f["file"], "severity": f["severity"]})
    return out


def ship_report(c: dict) -> list[str]:
    def row(f):
        return f"  {f['key']} {f['version']} in {f['file']} — " + (f"fixed in {f['fixed']}" if f["fixed"] else "no published fix")
    out = [f"ship check: {'INCOMPLETE — not a clean result · ' if c['errors'] else ''}{len(c['critical'])} critical · {len(c['unrated'])} unrated · {len(c['self'])} cleared only by this change · "
           f"{c['cleared']} cleared before · looked up now by: {', '.join(c['ran']) or 'nothing'}"]
    for k, title in (("critical", "CRITICAL — upgrade it, or decide it:"), ("unrated", "UNRATED — nobody published a severity, so it needs a decision:"),
                     ("self", "CLEARED BY THIS CHANGE — a person has to agree:")):
        out += [title, *map(row, c[k])] if c[k] else []
    return out + [f"NOT CHECKED — {e}" for e in c["errors"]] + [f"note: {n}" for n in c["notes"]]


def ship_exit(c: dict) -> int:
    return 2 if c["critical"] or c["unrated"] or c["errors"] else 3 if c["self"] else 0


# ------------------------------------------------------------------ commands


def cmd_run(a):
    sel = [e for e in entries() if a.at in e["at"]]
    whole = a.at == "deploy"
    base = a.base or git("rev-parse", "origin/HEAD" if a.at == "ship" else "HEAD")
    if a.at == "task" and not a.base:
        sys.exit("run --at task needs --base <the task's first parent>")
    state = run_entries(sel, a.at, base, a.url or "", whole=whole)
    v = verdict(state)
    sig = signals(base, git("rev-parse", "HEAD")) if a.at in ("task", "ship") else []
    print(summary(v, sig))
    for f in v["undecided"]:
        print("NEW", line(f))
    for f in v["held"]:
        print("HELD", line(f))
    for s in sig:  # never a hold here: the push asks the person, so the report names them early
        print("SIGNAL", sline(s))
    watch = HERE / "watch.py"
    if watch.is_file() and a.at in ("task", "ship"):
        # Advisories are published on their own clock: refresh the whole-tree check beside the work
        # (detached, never waited on), and print the open count the last check left.
        subprocess.run([sys.executable, str(watch), "refresh", "--if-older", "--background"], cwd=ROOT)
        print(subprocess.run([sys.executable, str(watch), "open", "--line"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip())


def cmd_gate(a):
    global RULES_AT
    origin, head = git("rev-parse", "origin/HEAD"), git("rev-parse", "HEAD")
    if not origin:
        print("security gate: no origin/HEAD — run `git remote set-head origin -a`", file=sys.stderr)
        sys.exit(2)
    # Beside the slots, never after them: both have to fit in the hook's time.
    live = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "ship-check", "--json", "--rules", origin,
                             *([] if a.deploys else ["--tries", "1"])], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    RULES_AT = origin
    ship = [e for e in entries() if "ship" in e["at"]]
    have = latest(head)
    # A stored result counts only if it was a ship run whose range reaches back to origin:
    # a task review's narrower range never stands in for what is about to be pushed.
    valid = {n: r for n, r in have.items() if r.get("at") == "ship" and ancestor(r.get("base", ""), origin)}
    state = {e["name"]: valid[e["name"]] for e in ship if e["name"] in valid}
    missing = [e for e in ship if e["name"] not in valid]
    if missing:
        state.update(run_entries(missing, "ship", origin, "", whole=False))
    reasons = []
    v = verdict(state, decisions(origin))
    sig = signals(origin, head, v)
    reasons += [f"slot errored twice: {n} (see its log under .claude/scans/)" for n in v["errored"]]
    if v["undecided"]:
        reasons.append(f"{len(v['undecided'])} new finding(s) need a vex.yaml decision — `scan.py status` lists them")
    if v["held"]:
        reasons.append(f"{len(v['held'])} finding(s) hold the ship (affected, not low) — fix or file them")
    reasons += unproven_fixes(origin)
    said, err = live.communicate()
    try:
        crit = json.loads(said)
    except ValueError:
        crit = {"critical": [], "unrated": [], "self": [], "cleared": 0, "ran": [], "notes": [],
                "errors": [f"ship-check crashed: {(err.strip().splitlines() or ['no output'])[-1]}"]}
    print(summary(v, sig), file=sys.stderr)
    print("\n".join(ship_report(crit)), file=sys.stderr)
    if a.deploys:
        if ship_exit(crit) == 2:
            reasons.append("this push reaches the default branch or production, and the ship check above holds")
        sig += [{"kind": "critical-cleared", "file": f["file"], "line": 0, "text": f"{f['key']} cleared by this push itself"} for f in crit["self"]]
    elif ship_exit(crit):
        print("  This branch may still be pushed. A pull request check and the deploy hold on the same list.", file=sys.stderr)
    for s in sig:
        print("SIGNAL", sline(s), file=sys.stderr)
    if reasons:
        print("security gate:\n  " + "\n  ".join(reasons), file=sys.stderr)
        sys.exit(2)
    if sig:
        print(f"security gate: {len(sig)} signal(s) above only a person may accept", file=sys.stderr)
        sys.exit(3)


def cmd_ship_check(a):
    c = ship_check(a.rules or "", a.image or "", a.tries)
    print(json.dumps(c) if a.json else "\n".join(ship_report(c)))
    sys.exit(ship_exit(c))


def cmd_tools(a):
    """Each slot command's first word, looked for before the work instead of at the push."""
    want = {}
    for e in entries():
        if e.get("command") and (not a.at or a.at in e["at"]):
            want.setdefault(shlex.split(e["command"])[0], []).append(e["name"])
    gone = {t: n for t, n in want.items() if not shutil.which(t)}
    for t, n in gone.items():
        print(f"missing: {t} (slot entries: {', '.join(n)})")
    sys.exit(1 if gone else 0)


def cmd_baseline(a):
    """Existing findings at origin/HEAD become backlog, so the first push still reviews the
    unpushed work instead of baselining it."""
    origin = git("rev-parse", "origin/HEAD") or git("rev-parse", "HEAD")
    sel = [e for e in entries() if {"task", "ship"} & set(e["at"]) and e.get("command")]
    state = at_commit(origin, sel)
    rows = sorted({f"{f['slot']} {f['key']} {f['severity']} {f['rule']} {f['file']}"
                   for r in state.values() for f in r["findings"]})
    BASELINE.write_text("# scan-baseline.txt — findings that existed before the slots ran; backlog for /audit, never a hold.\n"
                        "# <slot> <key> <severity> <rule> <file>. Written only by `scan.py baseline`.\n" + "\n".join(rows) + "\n")
    for n, r in state.items():
        print(f"{n}: {r['state']} {r.get('seconds', 0)}s {len(r['findings'])} findings")


def cmd_status(a):
    global RULES_AT
    origin, head = git("rev-parse", "origin/HEAD"), git("rev-parse", "HEAD")
    RULES_AT = origin
    v = verdict(latest(head), decisions(origin) if origin else None)
    sig = signals(origin, head, v) if origin else []
    print(summary(v, sig))
    if not a.one_line:
        for f in v["undecided"]:
            print("NEW", line(f))
        for f in v["held"]:
            print("HELD", line(f))
        for s in sig:
            print("SIGNAL", sline(s))


def cmd_backlog(a):
    dec = decisions()
    rows = [ln.split(None, 4) for ln in read(BASELINE).splitlines() if ln and not ln.startswith("#")]
    open_ = [r for r in rows if r[1] not in dec]
    counted = [r for r in open_ if r[2] != "low"]
    if a.count:
        print(f"{len(counted)} backlog finding(s) above low, {len(open_) - len(counted)} low")
    else:
        for r in counted:
            print(" ".join(r))


def cmd_version_only(a):
    bad = version_only(a.base)
    for b in bad:
        print("NOT A VERSION CHANGE", b)
    print(f"manifests: {'version changes only' if not bad else f'{len(bad)} other line(s)'}")
    sys.exit(1 if bad else 0)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--at", required=True, choices=["task", "ship", "deploy"])
    r.add_argument("--base")
    r.add_argument("--url")
    g = sub.add_parser("gate")
    g.add_argument("--deploys", action="store_true", help="the push reaches the default branch, or this is a prod deploy")
    sc = sub.add_parser("ship-check")
    sc.add_argument("--rules")
    sc.add_argument("--image")
    sc.add_argument("--tries", type=int, default=2)
    sc.add_argument("--json", action="store_true")
    tl = sub.add_parser("tools")
    tl.add_argument("--at")
    sub.add_parser("baseline")
    s = sub.add_parser("status")
    s.add_argument("--one-line", action="store_true")
    b = sub.add_parser("backlog")
    b.add_argument("--count", action="store_true")
    vo = sub.add_parser("version-only")
    vo.add_argument("--base", required=True)
    a = p.parse_args()
    {"run": cmd_run, "gate": cmd_gate, "ship-check": cmd_ship_check, "tools": cmd_tools, "baseline": cmd_baseline,
     "status": cmd_status, "backlog": cmd_backlog, "version-only": cmd_version_only}[a.cmd](a)


if __name__ == "__main__":
    main()
