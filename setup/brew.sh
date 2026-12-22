#!/bin/bash
# Installs from Homebrew the tools in brew.txt that the distro did not provide.
# Each formula has the same name as its command.

config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config"
status=0

# Stop at Ctrl-C even if the running command handles it and exits normally.
trap 'exit 130' INT

while read -r formula || [ -n "$formula" ]; do
  if [ -z "$formula" ] || command -v "$formula" >/dev/null; then
    continue
  fi
  if ! brew install "$formula" </dev/null; then
    echo "warning: $formula: brew install failed" >&2
    status=1
  fi
done <"$config/brew.txt"

exit "$status"
