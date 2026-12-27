#!/usr/bin/env bash
# Pull the latest data and serve the dashboard on http://localhost:9000
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if git rev-parse --abbrev-ref '@{upstream}' >/dev/null 2>&1; then
  git pull --rebase --autostash || echo "warning: git pull failed, serving local data" >&2
else
  echo "note: no git upstream, serving local data" >&2
fi

cd web
if [[ ! -d node_modules || package-lock.json -nt node_modules/.package-lock.json ]]; then
  npm ci --no-fund --no-audit
  rm -rf dist
fi
if [[ ! -f dist/index.html ]] ||
  [[ -n "$(find src index.html vite.config.ts package.json -newer dist/index.html -print -quit)" ]]; then
  npm run build
fi
exec npm run preview
