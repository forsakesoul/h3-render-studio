#!/bin/zsh
set -eu
cd "${0:A:h}"
if [[ ${1:-} == --browser-launch ]]; then
  exec /usr/bin/python3 agent.py http://127.0.0.1:18766 --no-open --approve-launch "${2:-}"
fi
if ! command -v npm >/dev/null; then
  print -u2 '请先安装 Node.js（含 npm）并重新打开工作台。 / Install Node.js with npm and reopen the studio.'
  exit 1
fi
if ! /usr/bin/python3 -c 'import PIL' >/dev/null 2>&1; then
  print -u2 '连接器用 /usr/bin/python3 启动，但该解释器无法导入 Pillow。请运行：/usr/bin/python3 -m pip install --user Pillow，然后重新打开工作台。 / Install Pillow with /usr/bin/python3 -m pip install --user Pillow and reopen the studio.'
  exit 1
fi
(cd web && { [[ -x node_modules/.bin/esbuild ]] || npm ci; } && npm run build)
if /usr/sbin/lsof -a -nP -iTCP:18766 -sTCP:LISTEN -c Python >/dev/null 2>&1; then
  open 'http://127.0.0.1:18766/open'
else
  exec /usr/bin/python3 agent.py http://127.0.0.1:18766
fi
