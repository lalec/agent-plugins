#!/bin/bash
# Regression cases for "nothing goes live with a known critical": scan.py ship-check, the push hook around it and
# the GitHub action. Run on Linux: bash tests/ship-check-cases.sh. Each verdict is asked with CLAUDE_CODE_REMOTE
# unset and set, and must be the same. A stub stands in for the scanner and reports what is "published today".
# Exit 1 on any failure.
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); n=0; f=0; trap 'rm -rf "$T"' EXIT
block() { awk -v s="## § $1" 'index($0, s) == 1 {f=1} f && /^```bash/ {g=1; next} g && /^```/ {exit} g' "$HERE/shared/tpl-skill-guard.md" | sed 's/<PREFIX>/x/g'; }
check() { n=$((n+1)); [ "$1" = "$2" ] || { f=$((f+1)); echo "FAIL want $1 got $2: $3"; }; }

export GIT_CONFIG_GLOBAL="$T/gitconfig" STUB="$T/stub" CLAUDE_CODE_SESSION_ATTENDED=1 no_proxy='*'
git config --global user.email t@example.com; git config --global user.name t; git config --global init.defaultBranch main
git init -q --bare "$T/origin"; git clone -q "$T/origin" "$T/w" 2>/dev/null; cd "$T/w" || exit 1
R=.claude/skills/x-review; mkdir -p $R/scripts $R/references .claude/graph .claude/hooks .github/actions/ship-check "$STUB" "$T/bin"
cp "$HERE"/shared/{scan,findings,watch}.py $R/scripts/; cp "$HERE/shared/graph.py" .claude/graph/
cp "$HERE/shared/ship-check/action.yml" .github/actions/ship-check/; sed 's/<PREFIX>/x/g' "$HERE/shared/ship-check/ship-check.sh" > .github/actions/ship-check/ship-check.sh
for h in security-gate.sh push-match.sh; do block "$h" > ".claude/hooks/$h"; done
# Without a network the alias lookup finds nothing, as it must for the unrated cases here.
sed -i 's|^OSV = .*|OSV = "http://127.0.0.1:9/"|' $R/scripts/findings.py
cat > "$T/bin/stubscan" <<'S'
#!/bin/bash
echo "$2" >> "$STUB/runs"; cat "$STUB/log" 2>/dev/null
cp "$STUB/published.json" "$1"; exit "$(cat "$STUB/rc" 2>/dev/null || echo 0)"
S
chmod +x "$T/bin/stubscan"; export PATH="$T/bin:$PATH"
cat > $R/references/scanners.yaml <<'S'
scanners:
  - name: deps
    slot: dependencies
    at: [task, ship]
    paths: '$DEPENDENCY_MANIFESTS'
    command: 'stubscan {out} tree'
    format: osv-json
  - name: image
    slot: image
    at: [ship]
    command: ''
S
echo 'statements: []' > $R/references/vex.yaml; printf "PATH_MAP=(\n)\nDEPENDENCY_MANIFESTS='^lock\$'\n" > .claude/hooks/governed-paths.conf
echo 1 > lock; echo 1 > app; git add -A; git commit -qm base; git push -q origin HEAD:main 2>/dev/null; git remote set-head origin main; BASE=$(git rev-parse HEAD)

pub() {  # pub <id>:<package>:<score> … — what the database says today
  python3 - "$@" > "$STUB/published.json" <<'P'
import json, sys
print(json.dumps({"results": [{"source": {"path": "lock"}, "packages": [
    {"package": {"name": p, "version": "1.0.0"}, "vulnerabilities": [{"id": i}], "groups": [{"ids": [i], "max_severity": s}]}
    for i, p, s in (a.split(":") for a in sys.argv[1:])]}]}))
P
}
vex() { printf 'statements:\n' > $R/references/vex.yaml; printf '%s\n' "$@" >> $R/references/vex.yaml; }
commit() { git add -A; git commit -qm "$1"; }
fresh() { git checkout -q -B "${1:-main}" "$BASE"; git push -qf origin "$BASE:main" 2>/dev/null; git fetch -q origin; rm -rf .claude/scans "$STUB/rc" "$STUB/log"; pub; }
both() {  # both <want> <what> <command…>: the same verdict on a person's machine and in a cloud session
  local want=$1 what=$2 a b; shift 2
  a=$(env -u CLAUDE_CODE_REMOTE "$@"); check "$want" "$a" "$what"; b=$(CLAUDE_CODE_REMOTE=true "$@"); check "$a" "$b" "$what, cloud against laptop"
}
export -f 2>/dev/null
cat > "$T/bin/hold" <<'S'
#!/bin/bash
# hold push|prod [branch]: what the hook answers — pass, ask or held. A cloud session's own question about the
# default branch is not a security verdict, so it reads as pass when it names no signal.
if [ "$1" = prod ]; then J='{"session_id":"s","tool_input":{"skill":"x-deploy","args":"target: prod"}}'
else J=$(jq -n --arg c "git push origin ${2:-main}" '{session_id: "s", tool_input: {command: $c}}'); fi
export CLAUDE_PROJECT_DIR=$PWD; O=$(printf '%s' "$J" | bash .claude/hooks/security-gate.sh 2>"$STUB/err"); RC=$?
[ $RC = 2 ] && { echo held; exit; }
printf '%s' "$O" > "$STUB/said"; case $O in *"Security signals"*) echo ask;; *) echo pass;; esac
S
cat > "$T/bin/live" <<'S'
#!/bin/bash
# live [image]: the GitHub action's exit code on this commit
SHIP_CHECK_NO_INSTALL=1 DEFAULT_BRANCH=main IMAGE="${1:-}" bash .github/actions/ship-check/ship-check.sh > "$STUB/live" 2>&1; echo $?
S
chmod +x "$T/bin/hold" "$T/bin/live"
C=GHSA-crit:vite:9.8; D=GHSA-two:pillow:9.1

# The four ways a critical used to pass.
fresh; echo 2 > app; commit "no manifest touched"; pub $C
both held "critical published, push touches no manifest" hold push
both held "the same before a prod deploy" hold prod
both 2 "the same on GitHub" live
fresh; echo 2 > lock; commit "manifest touched"; pub $C
both held "critical in a package that was already there" hold push
fresh; echo 2 > lock; commit "scanned clean first"
both pass "nothing published" hold push; both 0 "nothing published, on GitHub" live
pub $C; both held "published after this very commit was scanned clean" hold push; both 2 "green check, then published before the deploy" live
fresh; echo 2 > app; commit "database down"; echo 127 > "$STUB/rc"
both held "database unreachable, an empty but valid report" hold push; both 2 "database unreachable, on GitHub" live
fresh; echo 2 > lock; commit "database down at task review"; echo 127 > "$STUB/rc"
python3 $R/scripts/watch.py refresh; check 1 "$(python3 $R/scripts/watch.py open --line | grep -c 'last check failed')" "a failed check is not zero advisories"
check errored "$(python3 $R/scripts/scan.py run --at task --base "$BASE" >/dev/null; python3 -c 'import glob,json; print(json.load(open(glob.glob(".claude/scans/*/state.json")[0]))["deps"]["state"])')" "a failed run is errored at task review too"
fresh; echo 'Error during extraction: (extracting as x) b/lock: could not extract' > "$STUB/log"
both 2 "part of the tree could not be read" live
fresh; mv "$T/bin/stubscan" "$T/bin/gone"; both 2 "scanner not installed" live
check 1 "$(python3 $R/scripts/scan.py tools >"$STUB/tools"; echo $?)" "tools names a missing scanner"; check 1 "$(grep -c 'missing: stubscan' "$STUB/tools")" "by name"
mv "$T/bin/gone" "$T/bin/stubscan"; check 0 "$(python3 $R/scripts/scan.py tools; echo $?)" "tools is quiet when all are there"

# A work branch is told, not stopped.
fresh work; echo 2 > app; commit "fixes one of two"; pub $C
both pass "a work branch with a critical still pushes" hold push work
check 1 "$(jq -r .systemMessage "$STUB/said" | grep -c 'GHSA-crit@vite')" "and lists it"
pub $C $D; both held "the default branch with two" hold push main
fresh work; echo 2 > app; commit x; echo 127 > "$STUB/rc"; both pass "database down, no manifest touched, work branch" hold push work

# What clears one.
S1='- id: GHSA-crit' S2='    package: vite@1.0.0'
stated() { fresh; pub $C; vex "  $S1" "$S2" "$@"; commit statement; git push -qf origin HEAD:main 2>/dev/null; git fetch -q; echo 3 > app; commit after; }
stated '    status: not_affected'; both pass "not_affected, already on the default branch" hold push; both 0 "the same on GitHub" live
stated '    status: affected' '    addressed: item'; mkdir -p docs; printf '### t\n- **Id:** item\n- **Status:** open\n' > docs/roadmap.md; commit filed
both held "a filed item is a plan, not a clearance" hold push; both 2 "the same on GitHub" live
stated '    status: under_investigation'; both 2 "not decided yet" live
stated '    status: fixed'; both 2 "marked fixed and still found" live
stated '    status: affected' '    ship_until: 2999-01-01' "    ship_reason: 'dev only'"; both pass "accepted, date ahead" hold push; both 0 "the same on GitHub" live
stated '    status: affected' '    ship_until: 2001-01-01'; both held "accepted, date passed" hold push; both 2 "the same on GitHub" live
stated '    status: affected' '    ship_until: soon'; both 2 "a date nobody can read" live
fresh; pub $C; vex "  $S1" "$S2" '    status: not_affected'; commit "clears it itself"
both ask "cleared by this push itself" hold push; both 3 "the same on GitHub" live
fresh; pub $C; vex "  $S1" "$S2" '    status: affected' '    ship_until: 2999-01-01'; commit "accepts it itself"
both ask "accepted by this push itself" hold push; both 3 "the same on GitHub" live
fresh; vex "  $S1" "$S2" '    status: affected' '    ship_until: 2999-01-01'; commit "accepts it ahead of time"
both ask "an acceptance is a signal even before anything needs it" hold push work

# Ratings.
fresh; pub GHSA-u:zlib:; both 2 "nobody rated it: a decision, not a pass" live
stated2() { fresh; pub GHSA-u:zlib:; vex '  - id: GHSA-u' '    package: zlib@1.0.0' "$@"; commit s; git push -qf origin HEAD:main 2>/dev/null; git fetch -q; }
stated2 '    status: affected'; both 0 "unrated and decided" live
fresh; pub MAL-1:evil:; both 2 "a malicious package is critical without a score" live; check 1 "$(grep -c '^  MAL-1@evil' "$STUB/live")" "and is listed"
fresh; pub GHSA-h:vite:8.8; both 0 "high is for the normal gate" live

# The image that is about to go live.
fresh; both 2 "an image nothing reads" live app:1
sed -i "s/^  - name: image/  - name: built\n    slot: image\n    at: [fresh]\n    command: 'stubscan {out} {image}'\n    format: osv-json\n  - name: image/; s/at: \[task, ship\]/at: [task, ship, fresh]/" $R/references/scanners.yaml
commit slots; git push -qf origin HEAD:main 2>/dev/null; git fetch -q; : > "$STUB/runs"
both 0 "tree and image read" live app:1; check "app:1 tree" "$(sort -u "$STUB/runs" | xargs)" "the scanner was given the image"
both 0 "no image at a pull request" live; check 1 "$(grep -c 'the deploy checks the built one' "$STUB/live")" "and it says so"
pub $C; both 2 "critical in the image" live app:1

# A change cannot weaken the check it has to pass.
fresh; pub $C; sed -i "s/command: 'stubscan {out} tree'/command: ''/" $R/references/scanners.yaml; commit "blanks the slot"
both 2 "slot blanked by the change" live; both held "the same at the push" hold push
fresh; pub $C; echo 'def cmd_ship_check(): pass' > $R/scripts/scan.py; commit "guts the script"; both 2 "script replaced by the change" live
fresh; mkdir -p .github/workflows; echo 'uses: ./.github/actions/ship-check' > .github/workflows/deploy.yml; commit wf; git push -qf origin HEAD:main 2>/dev/null; git fetch -q
echo 'uses: nothing' > .github/workflows/deploy.yml; commit "drops the step"; both ask "the step taken out of a deploy workflow" hold push work
fresh; echo '# x' >> .github/actions/ship-check/ship-check.sh; commit "edits the action"; both ask "the action edited" hold push work
check "" "$(git worktree list | sed 1d)" "no checkout left behind"

check "$(grep -oE 'v[0-9.]+/osv-scanner_linux_amd64|osv-scanner v[0-9.]+|[0-9a-f]{64}' "$HERE/shared/ship-check/ship-check.sh" | grep -oE '[0-9]+\.[0-9.]+[0-9]|[0-9a-f]{64}' | sort)" \
  "$(grep osv-scanner -A1 "$HERE/shared/cloud-setup.sh" | grep -oE 'v[0-9.]+ .*[0-9a-f]{64}|[0-9a-f]{64}' | grep -oE '[0-9]+\.[0-9.]+[0-9]|[0-9a-f]{64}' | sort)" "the pinned scanner is the one cloud-setup.sh installs"
echo "$((n-f))/$n passed"
[ "$f" = 0 ]
