#!/usr/bin/env python3
"""The record of a /pilot run, kept in git so any machine or session can continue it.

  runs.py list                                   every unfinished run, and items finished but not merged
  runs.py start --goal TEXT --items a,b [--answers TEXT]   open this branch's record
  runs.py save  --item ID --stage dev|qa|done|failed|blocked [--next TEXT] [--add c,d] [--drop e]
  runs.py pause --until EPOCH --why TEXT         a limit: nobody else takes the run before EPOCH
  runs.py take  BRANCH [--onto OWN] [--force]    continue that run here (checks it out, claims it); --force also
                                                 takes one another session holds, for a person who says it is gone
  runs.py close                                  the run is finished: the record is removed

One file per run, `.claude/pilot/runs/<branch>.json`, on the run's own branch: it needs no permission for a
second branch, and it leaves with the run, so a merged branch carries none. Each command that changes it
commits that one file and nothing else. It never pushes: the run does, so the push hooks see every push.
Git is the lock: two sessions that take one run both push the same branch, and git accepts one of them.

`list` says who may continue a run: `mine`, `free` (paused past its wake-up, or silent for 6 h) or `held`.

Copied VERBATIM from the plugin's shared/runs.py - fix it there, never the copy.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

DIR = ".claude/pilot/runs"
SILENT = 6 * 3600        # a running record older than this belongs to a session that is gone
LATE = 1800              # a paused run gets this long after its wake-up before another may take it
STAGES = ("dev", "qa", "done", "failed", "blocked")
ENDED = ("done", "failed", "blocked")


def git(*args, check=True):
    p = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"runs.py: git {args[0]}: {(p.stderr or p.stdout).strip()}")
    return p.stdout.strip() if p.returncode == 0 else None


def me():
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or "unknown"


def default_ref():
    return git("rev-parse", "--abbrev-ref", "origin/HEAD", check=False) or next(
        (r for r in ("origin/main", "origin/master") if git("rev-parse", "--verify", "--quiet", r, check=False)), None)


def branch():
    b = git("symbolic-ref", "--short", "HEAD", check=False)
    if not b:
        sys.exit("runs.py: no branch is checked out; create one for this run")
    return b


def path_of(b):
    return f"{DIR}/{re.sub(r'[^A-Za-z0-9._-]', '-', b)}.json"


def load():
    p = path_of(branch())
    try:
        with open(p) as fh:
            return p, json.load(fh)
    except FileNotFoundError:
        sys.exit(f"runs.py: no run is open on {branch()}")


def store(path, rec, msg):
    rec["updated"] = int(time.time())
    os.makedirs(DIR, exist_ok=True)
    with open(path + ".tmp", "w") as fh:
        json.dump(rec, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(path + ".tmp", path)
    git("add", "-f", "--", path)                      # .claude/pilot/ is ignored; this file is the exception
    git("commit", "-q", "-m", f"run: {msg}", "--", path)
    print(f"saved: {msg} - now push this branch")


def ids(text):
    return [i.strip() for i in (text or "").split(",") if i.strip()]


def cmd_start(a):
    b, d = branch(), default_ref()
    if d and d.split("/", 1)[1] == b:
        sys.exit(f"runs.py: {b} is the default branch; create a branch for this run first")
    p = path_of(b)
    if os.path.exists(p):
        sys.exit(f"runs.py: a run is already open on {b}: continue it (runs.py take {b}) or close it")
    store(p, {"goal": a.goal, "branch": b, "owner": me(), "status": "running", "answers": a.answers or "",
              "started": int(time.time()), "next": "", "tasks": [{"id": i, "stage": "open"} for i in ids(a.items)]},
          f"start, {len(ids(a.items))} tasks")


def mine():
    p, r = load()
    if r["owner"] != me():
        sys.exit(f"runs.py: this run was taken over by session {r['owner']}: stop here, commit nothing more")
    return p, r


def cmd_save(a):
    p, r = mine()
    known = {t["id"]: t for t in r["tasks"]}
    if a.item:
        t = known.setdefault(a.item, {"id": a.item})
        if t not in r["tasks"]:
            r["tasks"].append(t)
        if a.stage:
            t["stage"], t["commit"] = a.stage, git("rev-parse", "--short", "HEAD")
    r["tasks"] += [{"id": i, "stage": "open"} for i in ids(a.add) if i not in known]
    r["tasks"] = [t for t in r["tasks"] if t["id"] not in ids(a.drop)]
    if a.next is not None:
        r["next"] = a.next
    r.update(status="running"); r.pop("until", None); r.pop("why", None)
    store(p, r, f"{a.item or 'task list'} {a.stage or 'updated'}")


def cmd_pause(a):
    p, r = mine()
    r.update(status="paused", until=a.until, why=a.why)
    store(p, r, f"paused, {a.why}")


def cmd_close(a):
    p, r = mine()
    left = [t["id"] for t in r["tasks"] if t["stage"] not in ENDED]
    if left and not a.force:
        sys.exit(f"runs.py: not finished, {len(left)} left: {', '.join(left)}. Work them, or --force to give the rest up")
    git("rm", "-q", "-f", "--", p)
    git("commit", "-q", "-m", "run: finished", "--", p)
    print("closed: now push this branch")


def standing(r, now):
    if r.get("owner") == me():
        return "mine"
    if r.get("status") == "paused":
        return "free" if now > r.get("until", 0) + LATE else "held"
    return "free" if now - r.get("updated", 0) > SILENT else "held"


def refs():
    """Every branch that could carry a run: the remote ones, then local ones the remote has no copy of."""
    out = {}
    lines = (git("for-each-ref", "--format=%(refname)", "refs/remotes/origin", "refs/heads") or "").splitlines()
    for line in sorted(lines, reverse=True):          # refs/remotes before refs/heads
        name = re.sub(r"^refs/(remotes/origin|heads)/", "", line)
        if name != "HEAD" and (name not in out or line.startswith("refs/heads/") and
                               git("merge-base", "--is-ancestor", out[name], line, check=False) is not None):
            out[name] = line                          # a local branch that is ahead speaks for itself
    return out


def done_items(ref, parse):
    text = git("show", f"{ref}:docs/roadmap.md", check=False)
    return {i["id"] for i in parse(text) if not i["open"]} if text else set()


def collect():
    fetched = not git("remote") or git("fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", check=False) is not None
    now, all_refs, d = time.time(), refs(), default_ref()
    tips = {n: git("rev-parse", r) for n, r in all_refs.items()}
    runs, unmerged = [], {}
    spec = importlib.util.spec_from_file_location("_graph", ".claude/graph/graph.py")
    parse = None
    if os.path.exists(".claude/graph/graph.py"):
        g = importlib.util.module_from_spec(spec); sys.modules["_graph"] = g; spec.loader.exec_module(g)
        parse = g.parse_roadmap
    base_done = done_items(d or "HEAD", parse) | done_items("HEAD", parse) if parse else set()
    for n, r in all_refs.items():
        # On the default branch: merged. On another branch that goes further: continued there, and that one speaks.
        holders = (git("for-each-ref", "--contains", tips[n], "--format=%(refname) %(objectname)",
                       "refs/remotes/origin", "refs/heads") or "").splitlines()
        if any(h.split()[0] == f"refs/remotes/{d}" or h.split()[1] != tips[n] for h in holders):
            continue
        text = git("show", f"{r}:{path_of(n)}", check=False)
        if text:
            try:
                rec = json.loads(text)
                runs.append((standing(rec, now), n, rec))
            except ValueError:
                print(f"unreadable record on {n}", file=sys.stderr)
        if parse:
            for i in done_items(r, parse) - base_done:
                unmerged.setdefault(i, n)
    return fetched, runs, unmerged


def ago(s):
    return f"{s // 3600:.0f} h" if s >= 3600 else f"{s // 60:.0f} min"


def cmd_list(a):
    fetched, runs, unmerged = collect()
    now = time.time()
    if a.json:
        print(json.dumps({"fetched": fetched, "runs": [{"standing": s, "branch": b, **r} for s, b, r in runs],
                          "unmerged": unmerged}, indent=1))
        return
    if not fetched:
        print("could not fetch: this shows only what this machine already knows")
    for s, b, r in sorted(runs, key=lambda x: x[0] != "mine"):
        t = r["tasks"]
        left = [x for x in t if x["stage"] not in ENDED]
        when = f"paused until {time.strftime('%d %b %H:%M', time.localtime(r['until']))} ({r.get('why', '')})" \
            if r.get("status") == "paused" else f"last saved {ago(int(now - r['updated']))} ago"
        print(f"{s}: {b} - {r['goal']} - {len(t) - len(left)}/{len(t)} ended - {when}")
        print("  left: " + (", ".join(x["id"] + ("" if x["stage"] == "open" else f" (after {x['stage']})") for x in left) or "close-out only"))
        if r.get("next"):
            print(f"  next: {r['next']}")
    for i, b in sorted(unmerged.items()):
        print(f"finished, not merged: {i} on {b}")
    if not runs:
        print("no unfinished run")


def cmd_take(a):
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("runs.py: tracked files have changes; commit or stash them first")
    fetched, runs, _ = collect()
    if git("remote") and not fetched:
        sys.exit("runs.py: cannot fetch, so nobody can tell whether this run is free")
    hit = [(s, r) for s, b, r in runs if b == a.branch]
    if not hit:
        sys.exit(f"runs.py: no unfinished run on {a.branch}")
    s, r = hit[0]
    if s == "held" and not a.force:
        sys.exit(f"runs.py: {a.branch} is held by another session; leave it")
    src, here = refs()[a.branch], git("symbolic-ref", "--short", "HEAD", check=False)
    target = a.branch
    if a.onto:                                        # a session that may push only its own branch
        d = default_ref()
        if here != a.onto or (d and git("merge-base", "--is-ancestor", "HEAD", d, check=False) is None):
            sys.exit(f"runs.py: {a.onto} must be checked out and hold nothing unmerged")
        target = a.onto
        git("merge", "-q", "--no-edit", src)
        if path_of(target) != path_of(a.branch):
            git("mv", "-f", path_of(a.branch), path_of(target))
            git("commit", "-q", "-m", f"run: moved from {a.branch}")
    elif here == target:
        git("merge", "-q", "--ff-only", src)
    elif git("rev-parse", "--verify", "--quiet", f"refs/heads/{target}", check=False):
        git("checkout", "-q", target); git("merge", "-q", "--ff-only", src)
    else:
        git("checkout", "-q", "-b", target, "--track", src)
    p = path_of(target)
    r.update(branch=target, owner=me(), status="running"); r.pop("until", None); r.pop("why", None)
    store(p, r, "continued by another session" if s != "mine" else "continued")
    print("push now. Refused as behind: another session took it, so leave it (git reset --hard @{u}). Refused because "
          f"this session may push only its own branch: go back to that branch and run `take {a.branch} --onto <it>`.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("start"); s.add_argument("--goal", required=True); s.add_argument("--items", default="")
    s.add_argument("--answers"); s.set_defaults(fn=cmd_start)
    s = sub.add_parser("save"); s.add_argument("--item"); s.add_argument("--stage", choices=STAGES)
    s.add_argument("--next"); s.add_argument("--add"); s.add_argument("--drop"); s.set_defaults(fn=cmd_save)
    s = sub.add_parser("pause"); s.add_argument("--until", type=int, required=True)
    s.add_argument("--why", required=True); s.set_defaults(fn=cmd_pause)
    s = sub.add_parser("take"); s.add_argument("branch"); s.add_argument("--onto")
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_take)
    s = sub.add_parser("close"); s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_close)
    a = ap.parse_args()
    top = git("rev-parse", "--show-toplevel")
    os.chdir(top)
    a.fn(a)


if __name__ == "__main__":
    main()
