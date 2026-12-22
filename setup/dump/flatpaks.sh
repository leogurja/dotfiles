#!/bin/bash

config="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/config"

if apps="$(flatpak list --app --columns=application)"; then
  printf '%s\n' "$apps" >"$config/flatpak-install.txt"
else
  echo "warning: flatpak-install.txt: could not list the installed apps" >&2
  exit 1
fi

overrides="$HOME/.local/share/flatpak/overrides"
if [ -d "$overrides" ]; then
  chezmoi add "$overrides"
fi
