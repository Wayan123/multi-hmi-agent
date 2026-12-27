#!/bin/bash
# The Linux half of .github/workflows/tests.yml. scripts/instabox-ci.sh runs it on a sandbox.
# It needs git, curl, uv and Node.js 22, and keeps downloads in CI_CACHE.
set -euo pipefail
cd "$(dirname "$0")/.."
export CI_CACHE=${CI_CACHE:-$PWD/.work/ci} PYTHONUTF8=1
mkdir -p "$CI_CACHE"
step() { printf '\n== %s (%ss)\n' "$1" "$SECONDS"; }

step "secrets in history"
gitleaks=$CI_CACHE/gitleaks-8.30.1
if [ ! -x "$gitleaks" ]; then
  curl -fsSL https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz -o "$CI_CACHE/gitleaks.tgz"
  echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  $CI_CACHE/gitleaks.tgz" | sha256sum -c -
  tar -xzf "$CI_CACHE/gitleaks.tgz" -C "$CI_CACHE" gitleaks
  mv "$CI_CACHE/gitleaks" "$gitleaks"
fi
"$gitleaks" git --redact --no-banner --log-opts=HEAD .

node24=$CI_CACHE/node24
if [ ! -x "$node24/bin/node" ]; then
  step "download Node.js 24"
  sums=$(curl -fsSL https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt)
  file=$(awk '/linux-x64\.tar\.xz$/ {print $2}' <<< "$sums")
  curl -fsSL "https://nodejs.org/dist/latest-v24.x/$file" -o "$CI_CACHE/$file"
  (cd "$CI_CACHE" && grep " $file\$" <<< "$sums" | sha256sum -c -)
  mkdir -p "$node24"
  tar -xJf "$CI_CACHE/$file" -C "$node24" --strip-components=1
  rm "$CI_CACHE/$file"
fi

for python in 3.10 3.11 3.13; do
  step "Python $python"
  uv venv -q --clear --seed --python "$python" "$CI_CACHE/venv-$python"
  bin=$CI_CACHE/venv-$python/bin
  if [ "$python" = 3.10 ]; then # core only, without the graphics extra
    "$bin/python" -m pip install -q --no-deps .
    "$bin/weintek-writer" --help > /dev/null
    "$bin/python" -m unittest discover -s tests -p 'test_server.py'
    "$bin/python" -m unittest discover -s tests -p 'test_weintek*.py'
  else
    "$bin/python" -m pip install -q ".[render]"
    "$bin/weintek-writer" --help > /dev/null
    "$bin/haiwell-export" --help > /dev/null
    "$bin/python" -m unittest discover -s tests
  fi
done

step "Node.js scripts"
node --test tests/conveyor.test.cjs tests/haiwell_replay.test.cjs

for path in "$PATH" "$node24/bin:$PATH"; do
  step "Node-RED HMI, Node.js $(PATH=$path node -v)"
  (cd examples/nodered/multi-plc && export PATH=$path && npm ci --ignore-scripts --no-audit --no-fund && npm test)
done
step "all Linux checks passed"
