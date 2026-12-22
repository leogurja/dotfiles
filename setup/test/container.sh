#!/bin/bash
# Runs install.sh from scratch in a container, with short package lists.
# Usage: container.sh fedora|ubuntu   (needs podman, takes several minutes)
#
# Runs without a terminal and with passwordless sudo, so it does not cover the
# sudo prompt, the GitHub login or Ctrl-C. unit.sh covers the last two.

distro="$1"
case "$distro" in
  fedora)
    image=registry.fedoraproject.org/fedora:44
    prepare="dnf install -y systemd sudo curl"
    packages="fish starship topgrade"
    ;;
  ubuntu)
    image=docker.io/library/ubuntu:26.10
    prepare="apt-get update && apt-get install -y systemd sudo curl ca-certificates"
    packages="fish starship fd-find"
    ;;
  *)
    echo "usage: $0 fedora|ubuntu" >&2
    exit 2
    ;;
esac

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d)"
logs="$(mktemp -d -t "dotfiles-test-$distro-XXXXXX")"
name="dotfiles-test-$distro-$$"
status=0
trap 'podman rm -f "$name" >/dev/null 2>&1; rm -rf "$work"' EXIT

# A copy of the working tree, committed, so that chezmoi can clone it.
mkdir "$work/repo"
git -C "$root" ls-files -co --exclude-standard -z |
  tar -C "$root" --null --ignore-failed-read -cf - -T - 2>/dev/null | tar -C "$work/repo" -xf -
tr ' ' '\n' <<<"$packages" >"$work/repo/setup/config/$distro-install.txt"
# A theme: tiny, and needs no runtime.
echo org.gtk.Gtk3theme.Breeze >"$work/repo/setup/config/flatpak-install.txt"
git -C "$work/repo" init -q -b master
git -C "$work/repo" add -A
git -C "$work/repo" -c user.name=test -c user.email=test@localhost commit -qm test

podman build -q -t "dotfiles-test-$distro" - <<EOF >/dev/null || exit 1
FROM $image
RUN $prepare
RUN useradd -m -s /bin/bash tester && echo 'tester ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/tester
CMD ["/sbin/init"]
EOF
podman run -d --name "$name" --systemd=always --memory=6g --cpus=6 \
  -v "$work/repo:/src:ro,Z" "dotfiles-test-$distro" >/dev/null || exit 1

as_user() {
  podman exec -i -u tester -w /home/tester -e USER=tester \
    -e DOTFILES_REPO=file:///home/tester/dotfiles "$name" "$@"
}

check() {
  local description="$1" output
  shift
  if output="$("$@" 2>&1)"; then
    echo "  ok    $description"
  else
    echo "  FAIL  $description${output:+: $(tail -5 <<<"$output")}"
    status=1
  fi
}

# failed_steps <log>: the summary, without what cannot work in a container.
failed_steps() {
  sed -n 's/^  - //p' "$1" | grep -vxE 'GitHub login|Clock'
}

as_user cp -r /src dotfiles

echo "$distro: first run, log in $logs/1.log"
as_user bash <"$work/repo/setup/install.sh" >"$logs/1.log" 2>&1
check "finishes" grep -qE '^(Finished|All done)' "$logs/1.log"
check "no unexpected failure" test -z "$(failed_steps "$logs/1.log")"
for tool in node npx asdf chezmoi fish starship topgrade fd witr; do
  if [ "$tool $distro" != "fd fedora" ]; then
    check "$tool works in fish" as_user fish -lc "$tool --version"
  fi
done
check "replaces the distro's .bashrc" as_user cmp dotfiles/home/dot_bashrc .bashrc
check "applies every dotfile" as_user fish -lc 'chezmoi verify'
# shellcheck disable=SC2016
check "installs every skill" as_user bash -c \
  'test "$(ls .agents/skills | wc -l)" = "$(grep -c "\"sourceUrl\"" dotfiles/home/dot_agents/dot_skill-lock.json)"'
check "fish is the login shell" as_user bash -c 'getent passwd tester | grep -q /fish$'
check "installs the flatpak" as_user flatpak info org.gtk.Gtk3theme.Breeze

echo "$distro: second run, log in $logs/2.log"
as_user bash -c 'echo "# local edit" >>.bashrc
  echo "# new version" >>.local/share/chezmoi/home/dot_config/topgrade.toml'
as_user bash <"$work/repo/setup/install.sh" >"$logs/2.log" 2>&1
check "finishes" grep -qE '^(Finished|All done)' "$logs/2.log"
check "keeps a local edit" as_user grep -qx '# local edit' .bashrc
check "still applies the other dotfiles" as_user grep -qx '# new version' .config/topgrade.toml
check "only reports that edit" test "$(failed_steps "$logs/2.log")" = Dotfiles
check "does not reinstall Homebrew" test -z "$(grep 'Installation successful' "$logs/2.log")"

exit "$status"
