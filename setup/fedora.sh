#!/bin/bash
# Configures dnf and its extra repositories, then installs the packages in
# fedora-install.txt and removes the ones in fedora-remove.txt.

config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config"
status=0

# Stop at Ctrl-C even if the running command handles it and exits normally.
trap 'exit 130' INT

warn() {
  echo "warning: $1: $2" >&2
  status=1
}

sudo tee /etc/dnf/dnf.conf >/dev/null <<'EOF' || warn dnf.conf "could not write it"
# see `man dnf.conf` for defaults and possible options

[main]
assumeyes=True
installonly_limit=2
fastestmirror=True
max_parallel_downloads=10
EOF

for copr in atim/starship lilay/topgrade; do
  sudo dnf copr enable -y "$copr" || warn "$copr" "could not enable the COPR"
done

rpmfusion=https://mirrors.rpmfusion.org
release="$(rpm -E %fedora)"
sudo dnf install -y \
  "$rpmfusion/free/fedora/rpmfusion-free-release-$release.noarch.rpm" \
  "$rpmfusion/nonfree/fedora/rpmfusion-nonfree-release-$release.noarch.rpm" ||
  warn "RPM Fusion" "could not enable it"

mapfile -t install < <(grep . "$config/fedora-install.txt")
mapfile -t remove < <(grep . "$config/fedora-remove.txt")

# A failure here shows up in the check below, by package.
sudo dnf install -y --skip-unavailable "${install[@]}"
for package in "${install[@]}"; do
  rpm -q --whatprovides "$package" >/dev/null || warn "$package" "not installed"
done

sudo dnf remove -y "${remove[@]}" || warn "fedora-remove.txt" "could not remove the packages"
sudo dnf autoremove -y || warn autoremove "dnf autoremove failed"

exit "$status"
