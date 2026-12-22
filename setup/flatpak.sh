#!/bin/bash
# Installs the apps in flatpak-install.txt from Flathub, one at a time so that
# an app that left Flathub does not stop the others.

config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config"
status=0

# Stop at Ctrl-C even if the running command handles it and exits normally.
trap 'exit 130' INT

# Fedora may ship the remote disabled, hence the second command.
if ! sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo ||
  ! sudo flatpak remote-modify --enable flathub; then
  echo "warning: flathub: could not set up the remote" >&2
  exit 1
fi

while read -r app || [ -n "$app" ]; do
  if [ -z "$app" ] || flatpak info "$app" </dev/null >/dev/null 2>&1; then
    continue
  fi
  if ! sudo flatpak install -y --noninteractive flathub "$app" </dev/null; then
    echo "warning: $app: flatpak install failed" >&2
    status=1
  fi
done <"$config/flatpak-install.txt"

exit "$status"
