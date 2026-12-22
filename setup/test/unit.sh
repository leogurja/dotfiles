#!/bin/bash
# Tests for the setup scripts, with every system command faked.
# Usage: unit.sh [filter]   runs the tests whose name contains the filter.
# Each test runs in its own subshell on purpose.
# shellcheck disable=SC2016,SC2030,SC2031

source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
failures="$work/failures"
: >"$failures"

# Only these real commands are reachable, so a forgotten stub fails with
# "command not found" instead of touching the machine.
mkdir "$work/tools"
for tool in bash basename cat chmod cp cut diff dirname env grep head ln mkdir mktemp mv \
  readlink rm sed setsid sleep sort tail tee touch tr true uname wc; do
  ln -s "$(type -P "$tool")" "$work/tools/$tool"
done

# stub <command> [body]: fake a command; calls are recorded in $LOG.
stub() {
  printf '#!/bin/bash\necho "%s $*" >>"$LOG"\n%s\n' "$1" "${2:-}" >"$BIN/$1"
  chmod +x "$BIN/$1"
}

# check <description> <command...>: the command must succeed.
check() {
  local description="$1" output
  shift
  if output="$("$@" 2>&1)"; then
    echo "  ok    $description"
  else
    echo "  FAIL  $description${output:+: $output}"
    echo "$description" >>"$failures"
  fi
}

run_test() (
  HOME="$work/$1/home"
  BIN="$work/$1/bin"
  LOG="$work/$1/log"
  SETUP="$work/$1/setup"
  PATH="$BIN:$work/tools"
  export HOME BIN LOG PATH
  mkdir -p "$HOME" "$BIN"
  : >"$LOG"
  cp -r "$source_dir" "$SETUP"
  cd "$HOME" || exit 1
  stub sudo 'if [ "$1" = tee ]; then cat >>"$LOG"; else "$@"; fi'
  echo "$1"
  "$1"
)

test_dump_flatpaks() {
  stub flatpak 'printf "b.app\na.app\n"'
  bash "$SETUP/dump/flatpaks.sh"
  check "writes the list" diff <(printf 'b.app\na.app\n') "$SETUP/config/flatpak-install.txt"
  stub flatpak 'exit 1'
  bash "$SETUP/dump/flatpaks.sh"
  check "keeps the list when flatpak fails" grep -qx a.app "$SETUP/config/flatpak-install.txt"
}

test_brew() {
  local status
  stub brew '[ "$2" != bad ]'
  stub have
  printf 'have\n\nbad\nmissing' >"$SETUP/config/brew.txt"
  bash "$SETUP/brew.sh" 2>"$HOME/err"
  status=$?
  check "skips commands that exist" test -z "$(grep 'install have' "$LOG")"
  check "installs the last line without newline" grep -qx 'brew install missing' "$LOG"
  check "ignores blank lines" test "$(grep -c '^brew install' "$LOG")" = 2
  check "reports failure" test "$status" = 1
  check "names what failed" grep -q '^warning: bad' "$HOME/err"
}

test_node() {
  local status
  stub asdf '[ "$1 $2" = "plugin list" ] && echo nodejs; exit 0'
  bash "$SETUP/node.sh"
  check "does not re-add the plugin" test -z "$(grep 'plugin add' "$LOG")"
  check "installs latest" grep -qx 'asdf install nodejs latest' "$LOG"
  check "sets it for the user" grep -qx 'asdf set -u nodejs latest' "$LOG"

  : >"$LOG"
  stub asdf '[ "$1" != install ]'
  bash "$SETUP/node.sh" 2>"$HOME/err"
  status=$?
  check "adds the plugin when missing" grep -qx 'asdf plugin add nodejs' "$LOG"
  check "reports failure" test "$status" = 1
  check "names what failed" grep -q '^warning: nodejs' "$HOME/err"
}

test_flatpak() {
  local status
  stub flatpak 'case "$*" in *"info has.app") ;; *" info "* | info* | *gone.app) exit 1 ;; esac'
  printf 'has.app\n\ngone.app\nnew.app' >"$SETUP/config/flatpak-install.txt"
  bash "$SETUP/flatpak.sh" 2>"$HOME/err"
  status=$?
  check "adds flathub" grep -q 'remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo' "$LOG"
  check "enables flathub" grep -q '^flatpak remote-modify --enable flathub' "$LOG"
  check "skips installed" test -z "$(grep 'install.*has.app' "$LOG")"
  check "continues after a missing app" grep -q '^flatpak install .*flathub new.app' "$LOG"
  check "ignores blank lines" test "$(grep -c '^flatpak install' "$LOG")" = 2
  check "reports failure" test "$status" = 1
  check "names what failed" grep -q '^warning: gone.app' "$HOME/err"
}

for name in $(compgen -A function test_); do
  if [[ "$name" == *"${1:-}"* ]]; then
    run_test "$name"
  fi
done

if [ -s "$failures" ]; then
  echo "$(wc -l <"$failures") failed"
  exit 1
fi
echo "all passed"
