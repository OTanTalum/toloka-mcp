#!/bin/sh
set -eu
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
    installer=$(mktemp)
    trap 'rm -f "$installer"' EXIT
    curl -fsSL https://astral.sh/uv/install.sh -o "$installer"
    sh "$installer"
fi
package='toloka-mcp @ https://github.com/OTanTalum/toloka-mcp/archive/621a91041e9f888495d0c94f0bac1a5f88244d38.zip#sha256=be4a967c88affe133baa3a12a7e7d18718f8a6285389719859b698ed258678b1'
uv tool install --python 3.12 --reinstall-package toloka-mcp "$package"
bin=$(uv tool dir --bin)
uv tool update-shell || printf 'Add %s to PATH.\n' "$bin"
printf 'Next launch: %s/toloka\n' "$bin"
if [ -t 0 ]; then
    "$bin/toloka" setup
else
    "$bin/toloka" setup </dev/tty
fi
