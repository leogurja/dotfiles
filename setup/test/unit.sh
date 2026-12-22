#!/bin/bash
# Tests for the setup scripts, with every system command faked.
# Usage: unit.sh [filter]   runs the tests whose name contains the filter.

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
  # shellcheck disable=SC2016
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
  # shellcheck disable=SC2016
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
