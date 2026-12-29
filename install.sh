#!/bin/bash
# Sets up a new Fedora machine. Safe to run again.
#   curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/install.sh | bash
# Installs everything, or only the formulae it is given. For the rest, see src/cli.py.

archive="${DOTFILES_ARCHIVE:-https://github.com/leogurja/dotfiles/archive/refs/heads/master.tar.gz}"

# A function, so that a download that is cut short runs nothing.
main() {
  local root
  root="$(dirname -- "$0")"
  # $0 is only "bash" when piped, and this file may have been downloaded alone.
  if [ "${0##*/}" != install.sh ] || [ ! -f "$root/src/cli.py" ]; then
    set -o pipefail
    root="$(mktemp -d)" || exit 1
    # shellcheck disable=SC2064
    trap "rm -rf '$root'" EXIT
    if ! curl -fsSL "$archive" | tar -xz -C "$root" --strip-components=1; then
      echo "error: could not download the setup" >&2
      exit 1
    fi
  fi
  python3 -B "$root/src/cli.py" install "$@"
  exit
}

main "$@"
