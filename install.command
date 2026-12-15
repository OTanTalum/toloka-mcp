#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

if ! command -v uv >/dev/null || ! command -v codex >/dev/null; then
  if ! command -v brew >/dev/null; then
    echo "Встановіть Homebrew з https://brew.sh або окремо uv та Codex CLI. Потім повторіть запуск."
    exit 1
  fi
  command -v uv >/dev/null || brew install uv
  command -v codex >/dev/null || brew install --cask codex
fi

uv run --frozen python -m playwright install chromium
if ! uv run --frozen python kit.py status; then
  uv run --frozen python kit.py login
fi
read -r "answer?Підключити UTP.to через логін і пароль? [y/N] "
if [[ "$answer" == [yYтТ] ]]; then
  uv run --frozen python kit.py login utp || echo "UTP не підключено. Повторіть login utp пізніше."
fi
uv run --frozen python smoke.py
codex login status || codex login
uv run --frozen python kit.py codex
codex mcp get toloka
echo "Готово. У Codex введіть /mcp для перевірки. Для повторного запуску відкрийте start.command."
exec codex
