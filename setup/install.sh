#!/bin/bash
# Sets up a new Fedora or Ubuntu machine. Safe to run again.
#   curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/setup/install.sh | bash

# Some functions are only called through run_step.
# shellcheck disable=SC2329

# These are replaced by the tests.
dotfiles_repo="${DOTFILES_REPO:-leogurja}"
os_release="${OS_RELEASE:-/etc/os-release}"
brew_prefix="${BREW_PREFIX:-/home/linuxbrew/.linuxbrew}"

failed=()

die() {
  echo "error: $1" >&2
  exit 1
}

# run_step <name> <command...>: a step that may fail without stopping the rest.
run_step() {
  local name="$1"
  shift
  printf '\n==> %s\n' "$name"
  "$@" || failed+=("$name")
}

keep_sudo_alive() {
  while sleep 50 && kill -0 "$$"; do
    sudo -n true
  done >/dev/null 2>&1 &
  # shellcheck disable=SC2064
  trap "kill $!" EXIT
}

# What the next steps need, including Homebrew's requirements.
install_base_packages() {
  if [ "$distro" = fedora ]; then
    sudo dnf install -y curl git flatpak gh chezmoi gcc gcc-c++ make procps-ng file
  else
    # A fresh system updates itself in the background, so wait for the lock.
    sudo apt-get -o DPkg::Lock::Timeout=600 update
    sudo env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 \
      install -y curl git flatpak gh build-essential procps file
  fi
}

# With the token from this login, git needs neither a password nor an SSH key.
github_login() {
  if gh auth status >/dev/null 2>&1; then
    return
  fi
  if ! { : </dev/tty; } 2>/dev/null; then
    echo "warning: no terminal to log in to GitHub, run: gh auth login" >&2
    return 1
  fi
  gh auth login --hostname github.com --git-protocol https --web </dev/tty
}

install_homebrew() {
  local brew="$brew_prefix/bin/brew"
  if [ ! -x "$brew" ]; then
    NONINTERACTIVE=1 /bin/bash -c \
      "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  fi
  [ -x "$brew" ] && eval "$("$brew" shellenv bash)"
}

repo_path() {
  chezmoi git -- rev-parse --show-toplevel 2>/dev/null
}

apply_dotfiles() {
  local options=()
  # The distro creates files such as .bashrc, and without a terminal chezmoi
  # skips the ones it did not write. Overwrite them only the first time.
  if [ "$(chezmoi state get-bucket --bucket=entryState)" = "{}" ]; then
    options=(--force)
  fi
  chezmoi apply "${options[@]}"
  if ! chezmoi verify; then
    echo "warning: some dotfiles were not applied, see: chezmoi status" >&2
    return 1
  fi
}

use_fish() {
  local user fish
  user="$(id -un)"
  if [[ "$(getent passwd "$user")" == */fish ]]; then
    return
  fi
  if ! fish="$(command -v fish)"; then
    echo "warning: fish is not installed" >&2
    return 1
  fi
  if ! grep -qxF "$fish" /etc/shells; then
    echo "$fish" | sudo tee -a /etc/shells >/dev/null
  fi
  sudo usermod -s "$fish" "$user"
}

main() {
  # The rest of the script comes from stdin, which no command should read.
  exec </dev/null

  local distro repo
  # shellcheck source=/dev/null
  distro="$(. "$os_release" && echo "$ID")"
  case "$distro" in
    fedora | ubuntu) ;;
    *) die "only Fedora and Ubuntu are supported, this is '$distro'" ;;
  esac
  [ "$(id -u)" != 0 ] || die "run it as your user, not as root"

  sudo -n true 2>/dev/null || sudo -v || die "sudo is required"
  keep_sudo_alive

  printf '\n==> Base packages\n'
  install_base_packages || die "could not install the base packages"

  run_step "Clock" sudo timedatectl set-local-rtc 1
  run_step "GitHub login" github_login

  printf '\n==> Homebrew\n'
  install_homebrew || die "could not install Homebrew"

  printf '\n==> Dotfiles repo\n'
  command -v chezmoi >/dev/null || brew install chezmoi || die "could not install chezmoi"
  repo="$(repo_path)" ||
    { chezmoi init "$dotfiles_repo" && repo="$(repo_path)"; } ||
    die "could not download the dotfiles"

  run_step "Packages from $distro" bash "$repo/setup/$distro.sh"
  run_step "Homebrew packages" bash "$repo/setup/brew.sh"

  # The same as in .bashrc, which is not there yet.
  export ASDF_CONFIG_FILE="$HOME/.config/asdfrc"
  export ASDF_DATA_DIR="$HOME/.local/share/asdf"
  export PATH="$ASDF_DATA_DIR/shims:$PATH"
  run_step "Node.js" bash "$repo/setup/node.sh"

  # Also installs the agent skills, which need Node.js.
  run_step "Dotfiles" apply_dotfiles
  run_step "Login shell" use_fish
  run_step "Flatpaks" bash "$repo/setup/flatpak.sh"

  echo
  if [ "${#failed[@]}" -gt 0 ]; then
    echo "Finished, but these steps had problems (see the warnings above):"
    printf '  - %s\n' "${failed[@]}"
    exit 1
  fi
  echo "All done. Log out and back in to use the new shell."
  exit 0
}

main
