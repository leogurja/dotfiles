#!/bin/bash
set -euo pipefail

root=$(git rev-parse --show-toplevel)

"$root/scripts/setup/fedora.sh"
"$root/scripts/setup/flatpak.sh"
"$root/scripts/setup/brew.sh"

chezmoi apply
