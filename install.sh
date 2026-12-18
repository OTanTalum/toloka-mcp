#!/bin/sh
set -eu
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
    installer=$(mktemp)
    trap 'rm -f "$installer"' EXIT
    curl -fsSL https://astral.sh/uv/install.sh -o "$installer"
    sh "$installer"
fi
package='toloka-mcp @ https://github.com/OTanTalum/toloka-mcp/archive/0840506eca906e2d402c6a075b7cf13c813748b7.zip#sha256=70b0feb835fc0d4fbbabc5012a135d91ce90a5056c4839a5a13f4ed8f24ba42f'
uv tool install --python 3.12 --reinstall-package toloka-mcp "$package"
bin=$(uv tool dir --bin)
uv tool update-shell || printf 'Add %s to PATH.\n' "$bin"
printf 'Next launch: %s/toloka\n' "$bin"
if [ -t 0 ]; then
    "$bin/toloka" setup
else
    "$bin/toloka" setup </dev/tty
fi
