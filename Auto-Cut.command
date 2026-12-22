#!/bin/zsh
cd "$(dirname "$0")" || exit 1
if [[ ! -x .venv/bin/python ]]; then
  echo "Complete the Auto-Cut setup in the README first."
  read -r "?Press Enter to close."
  exit 1
fi
exec .venv/bin/python -B -m autocut app
