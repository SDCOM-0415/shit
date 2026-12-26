#!/bin/zsh
set -eu
cd "${0:A:h}"
if [[ ! -x .venv/bin/python ]]; then
  echo "请先按文档创建 .venv 并安装 psutil。"
  exit 1
fi
exec .venv/bin/python "$PWD/mac_agent.py" winserver
