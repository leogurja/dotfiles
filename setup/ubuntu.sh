#!/bin/bash
# Installs the packages in ubuntu-install.txt.

config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config"
status=0

# Stop at Ctrl-C even if the running command handles it and exits normally.
trap 'exit 130' INT

warn() {
  echo "warning: $1: $2" >&2
  status=1
}

# A fresh system updates itself in the background, so wait for the lock.
apt() {
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 "$@"
}

# Steam is a 32-bit package.
sudo dpkg --add-architecture i386 || warn i386 "could not enable the architecture"
apt update || warn apt "could not update the package lists"

packages=()
while read -r package || [ -n "$package" ]; do
  if [ -z "$package" ]; then
    continue
  fi
  # One unknown package makes apt-get refuse all of them.
  candidate="$(LC_ALL=C apt-cache policy "$package" | sed -n 's/^ *Candidate: //p')"
  if [ -z "$candidate" ] || [ "$candidate" = "(none)" ]; then
    warn "$package" "not available"
  else
    packages+=("$package")
  fi
done <"$config/ubuntu-install.txt"

apt install -y "${packages[@]}" || warn "${packages[*]}" "apt-get install failed"

# Ubuntu names the command fdfind.
mkdir -p "$HOME/.local/bin"
ln -sf /usr/bin/fdfind "$HOME/.local/bin/fd"

exit "$status"
