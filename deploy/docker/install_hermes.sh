#!/usr/bin/env bash
set -euo pipefail
pin=$(sed -n "s/^PIN = '\([0-9a-f]*\)'$/\1/p" /tmp/setup_hermes.py)
[[ "$pin" =~ ^[0-9a-f]{40}$ ]]
upstream=https://github.com/NousResearch/hermes-agent.git
mirror=$(mktemp -d)
trap 'rm -rf -- "$mirror"' EXIT
if [[ -f /opt/build-source/hermes.bundle ]]; then
    git init --bare "$mirror"
    printf '%s\n' "$pin" > "$mirror/shallow"
    git -C "$mirror" bundle unbundle /opt/build-source/hermes.bundle
else
    git clone --bare --depth 1 --branch v0.22.5 "$upstream" "$mirror"
fi
git -C "$mirror" cat-file -e "$pin^{commit}"
git -C "$mirror" update-ref refs/heads/main "$pin"
git -C "$mirror" fsck --full --no-reflogs
export HERMES_REPO_URL="file://$mirror"
git clone --depth 1 --branch main "$HERMES_REPO_URL" hermes-agent
[[ $(git -C hermes-agent rev-parse HEAD) == "$pin" ]]
bash hermes-agent/scripts/install.sh --dir "$HOME/hermes-agent" --commit "$pin" \
    --hermes-home "$HERMES_HOME" --non-interactive --skip-browser --skip-computer-use
git -C hermes-agent remote set-url origin "$upstream"
hermes --print-runtime-command --module types >/dev/null
mkdir -p "$HOME/workspace"
chmod 700 "$HOME/workspace" "$HERMES_HOME"
