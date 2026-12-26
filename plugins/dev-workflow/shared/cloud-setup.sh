#!/bin/bash
# cloud-setup.sh — setup script for a Claude Code cloud environment that runs dev-workflow projects.
# Load it in the environment dialog at claude.ai/code (Setup script → Choose file). Nothing in an install
# calls it: a cloud machine starts without the security scanners, and the push gate blocks every push
# while one is missing.
#
# Environment settings it relies on:
#   Network access: Limited, "Allow package managers" checked, plus these allowed domains
#     semgrep.dev      (Semgrep downloads its ruleset)
#     api.osv.dev      (osv-scanner looks up advisories)
#     api.deps.dev     (osv-scanner resolves indirect dependencies)
#   Environment variables: AGENT_BROWSER_EXECUTABLE_PATH=/usr/bin/google-chrome
#
# Runs as root on Ubuntu x86_64, and has to finish within about five minutes to be cached. Always exits 0,
# because a failing script stops the session from starting: a tool that did not install is named here and
# then holds the push. Versions are pinned, and binaries checked against the SHA-256 written here rather
# than one downloaded beside them. To bump one, change its version and its hash together.
set -uo pipefail

BIN=/usr/local/bin
WORK=$(mktemp -d)

# fetch REPO TAG ASSET SHA256 — download a GitHub release asset to $WORK, kept only when the hash matches.
fetch() {
  local out="$WORK/$3"
  curl -fsSL --retry 3 --max-time 120 -o "$out" "https://github.com/$1/releases/download/$2/$3" || return 1
  echo "$4  $out" | sha256sum --check --status && return 0
  echo "cloud-setup: $3 does not match its pinned hash, not installed" >&2
  rm -f "$out"
  return 1
}

install_gitleaks() {
  local asset=gitleaks_8.30.1_linux_x64.tar.gz
  fetch gitleaks/gitleaks v8.30.1 "$asset" 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb &&
    tar -xzf "$WORK/$asset" --no-same-owner -C "$BIN" gitleaks
}

install_osv_scanner() {
  local asset=osv-scanner_linux_amd64
  fetch google/osv-scanner v2.7.1 "$asset" fb7dab19a8bd9bbe5c3189f09d4b7ee1820c9553a23bac202648a56efd2f6ee8 &&
    install -m 755 "$WORK/$asset" "$BIN/osv-scanner"
}

install_trivy() {
  local asset=trivy_0.77.0_Linux-64bit.tar.gz
  fetch aquasecurity/trivy v0.77.0 "$asset" c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 &&
    tar -xzf "$WORK/$asset" --no-same-owner -C "$BIN" trivy
}

# Its own tool directory, readable by whichever user the session runs as.
install_semgrep() {
  UV_TOOL_DIR=/opt/uv-tools UV_TOOL_BIN_DIR="$BIN" UV_PYTHON_INSTALL_DIR=/opt/uv-python uv tool install --quiet semgrep==1.189.0
}

install_agent_browser() {
  npm install --global --no-audit --no-fund --loglevel=error agent-browser@0.45.0
}

for tool in gitleaks osv_scanner trivy semgrep agent_browser; do
  "install_$tool" > "$WORK/$tool.log" 2>&1 &
done
wait

for tool in gitleaks osv-scanner trivy semgrep agent-browser; do
  if version=$("$tool" --version 2>/dev/null | head -1) && [ -n "$version" ]; then
    echo "cloud-setup: $tool ready ($version)"
  else
    echo "cloud-setup: $tool NOT installed"
    tail -5 "$WORK/${tool//-/_}.log"
  fi
done
rm -rf "$WORK"
exit 0
