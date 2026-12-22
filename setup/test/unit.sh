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
  python3 readlink rm sed setsid sleep sort tail tee touch tr true uname wc; do
  ln -s "$(type -P "$tool")" "$work/tools/$tool"
done

# stub <command> [body]: fake a command; calls are recorded in $LOG.
stub() {
  printf '#!/bin/bash\necho "%s $*" >>"$LOG"\n%s\n' "$1" "${2:-}" >"$BIN/$1"
  chmod +x "$BIN/$1"
}

# Runs the command, except that tee writes to $LOG instead of a system file.
stub_sudo() {
  stub sudo 'case "$1" in tee) cat >>"$LOG" ;; -v) ;; -n) "${@:2}" ;; *) "$@" ;; esac'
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
  export HOME BIN LOG SETUP PATH
  mkdir -p "$HOME" "$BIN"
  : >"$LOG"
  cp -r "$source_dir" "$SETUP"
  cd "$HOME" || exit 1
  stub_sudo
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

test_fedora() {
  local status
  stub dnf
  stub rpm 'case "$*" in "-E %fedora") echo 44 ;; *gone) exit 1 ;; esac'
  printf 'steam\n\ngone' >"$SETUP/config/fedora-install.txt"
  bash "$SETUP/fedora.sh" 2>"$HOME/err"
  status=$?
  check "enables the COPRs" test "$(grep -cE '^dnf copr enable -y (atim/starship|lilay/topgrade)$' "$LOG")" = 2
  check "enables RPM Fusion" grep -q 'rpmfusion-free-release-44.*rpmfusion-nonfree-release-44' "$LOG"
  check "installs in one transaction" grep -q '^dnf install -y --skip-unavailable steam gone$' "$LOG"
  check "removes unwanted packages" grep -q '^dnf remove -y .*firefox.*libreoffice-\*' "$LOG"
  check "reports failure" test "$status" = 1
  check "names what was not installed" grep -q '^warning: gone' "$HOME/err"
}

test_fedora_ok() {
  stub dnf
  stub rpm
  bash "$SETUP/fedora.sh" >/dev/null
  check "succeeds when everything is installed" test "$?" = 0
}

test_ubuntu() {
  local status
  stub dpkg
  stub apt-get
  # Like the real one, translates its output unless told otherwise.
  stub apt-cache '[ "$LC_ALL" = C ] || { echo "  Candidato: 1.0"; exit; }
case "$2" in gone) ;; virtual) echo "  Candidate: (none)" ;; *) echo "  Candidate: 1.0" ;; esac'
  printf 'fish\n\nvirtual\ngone' >"$SETUP/config/ubuntu-install.txt"
  bash "$SETUP/ubuntu.sh" 2>"$HOME/err"
  status=$?
  check "enables i386 before updating" test "$(grep -n '^dpkg --add-architecture i386' "$LOG" | cut -d: -f1)" -lt "$(grep -n '^apt-get .*update' "$LOG" | cut -d: -f1)"
  check "installs only what is available" grep -q '^apt-get .*install -y fish$' "$LOG"
  check "waits for other apt processes" grep -q '^apt-get .*DPkg::Lock::Timeout=.* install' "$LOG"
  check "links fd" test "$(readlink "$HOME/.local/bin/fd")" = /usr/bin/fdfind
  check "reports failure" test "$status" = 1
  check "names the missing package" grep -q '^warning: gone' "$HOME/err"
  check "names the package without a version" grep -q '^warning: virtual' "$HOME/err"
}

# install_env: a machine where everything was already set up, with bash as the
# login shell. The scripts called by install.sh only record that they ran.
install_env() {
  rm -rf "$BIN" "$HOME/repo" "$HOME/brew"
  mkdir -p "$BIN" "$HOME/repo/setup" "$HOME/brew/bin"
  : >"$LOG"
  export REPO="$HOME/repo" BREW_PREFIX="$HOME/brew" OS_RELEASE="$HOME/os-release"
  export LOGIN_SHELL=/bin/bash
  echo ID=fedora >"$OS_RELEASE"
  local name
  for name in fedora ubuntu brew node flatpak; do
    echo "echo 'step $name' >>\"\$LOG\"" >"$REPO/setup/$name.sh"
  done
  for name in dnf apt-get timedatectl gh usermod curl fish; do
    stub "$name"
  done
  stub_sudo
  stub id 'case "$1" in -u) echo 1000 ;; *) echo tester ;; esac'
  stub getent 'echo "tester:x:1000:1000::/home/tester:$LOGIN_SHELL"'
  stub brew '[ "$1" != shellenv ] || echo "export PATH=\"$BREW_PREFIX/bin:\$PATH\""'
  mv "$BIN/brew" "$BREW_PREFIX/bin/brew"
  stub chezmoi 'case "$*" in
  "git -- rev-parse --show-toplevel") [ -e "$REPO/setup" ] && echo "$REPO" ;;
  init*) mv "$HOME/remote" "$REPO" ;;
esac'
}

# As in curl | bash, and without a terminal.
run_install() {
  setsid -w bash <"$SETUP/install.sh"
}

line_of() {
  grep -n -m 1 "$1" "$LOG" | cut -d: -f1
}

test_install_order() {
  install_env
  run_install >"$HOME/out" 2>&1
  check "succeeds" test "$?" = 0
  check "steps in order" diff <(printf 'step %s\n' fedora brew node flatpak) <(grep '^step' "$LOG")
  check "dotfiles after node" test "$(line_of '^chezmoi apply')" -gt "$(line_of '^step node')"
  check "sets the clock" grep -qx 'timedatectl set-local-rtc 1' "$LOG"
  check "changes the login shell" grep -qx "usermod -s $BIN/fish tester" "$LOG"

  install_env
  echo ID=ubuntu >"$OS_RELEASE"
  run_install >/dev/null 2>&1
  check "uses the Ubuntu script" diff <(printf 'step %s\n' ubuntu brew node flatpak) <(grep '^step' "$LOG")
}

test_install_refuses() {
  install_env
  echo ID=arch >"$OS_RELEASE"
  run_install >/dev/null 2>&1
  check "unsupported distro" test "$?" = 1
  check "touches nothing on it" test -z "$(grep -E '^(sudo|dnf|step)' "$LOG")"

  install_env
  stub id 'echo 0'
  run_install >/dev/null 2>&1
  check "root" test "$?" = 1
  check "touches nothing as root" test -z "$(grep -E '^(sudo|dnf|step)' "$LOG")"

  install_env
  stub sudo 'exit 1'
  run_install >/dev/null 2>&1
  check "sudo denied" test "$?" = 1
  check "installs nothing without sudo" test -z "$(grep -E '^(sudo dnf|step|curl)' "$LOG")"
}

test_install_truncated() {
  install_env
  local size
  size="$(wc -c <"$SETUP/install.sh")"
  head -c "$((size - 2))" "$SETUP/install.sh" | bash 2>/dev/null
  head -c "$((size - 10))" "$SETUP/install.sh" | bash 2>/dev/null
  head -c "$((size / 2))" "$SETUP/install.sh" | bash 2>/dev/null
  check "runs nothing" test "$size" -gt 0 -a ! -s "$LOG"
}

test_install_continues() {
  install_env
  echo 'echo "step node" >>"$LOG"; exit 1' >"$REPO/setup/node.sh"
  run_install >"$HOME/out" 2>&1
  check "exits nonzero" test "$?" = 1
  check "later steps still run" grep -qx 'step flatpak' "$LOG"
  check "names the step at the end" grep -q "^  - Node" "$HOME/out"
  check "does not name the others" test "$(grep -c '^  - ' "$HOME/out")" = 1
}

test_install_fatal() {
  install_env
  stub dnf 'exit 1'
  run_install >/dev/null 2>&1
  check "base packages" test "$?" = 1 -a -z "$(grep -E '^(step|chezmoi apply)' "$LOG")"

  install_env
  rm "$BREW_PREFIX/bin/brew"
  run_install >/dev/null 2>&1
  check "Homebrew" test "$?" = 1 -a -z "$(grep -E '^(step|chezmoi apply)' "$LOG")"

  install_env
  rm -r "$REPO"
  run_install >/dev/null 2>&1
  check "dotfiles repo" test "$?" = 1 -a -z "$(grep -E '^(step|chezmoi apply)' "$LOG")"
}

test_install_repo() {
  install_env
  rm -rf "$HOME/remote"
  mv "$REPO" "$HOME/remote"
  run_install >/dev/null 2>&1
  check "clones the dotfiles" grep -qx 'chezmoi init leogurja' "$LOG"
  check "uses the clone" grep -qx 'step flatpak' "$LOG"

  install_env
  run_install >/dev/null 2>&1
  check "keeps an existing clone" test -z "$(grep '^chezmoi init' "$LOG")"
}

test_install_apply() {
  install_env
  run_install >/dev/null 2>&1
  check "neither asks nor stops at an edited file" grep -qx 'chezmoi apply --no-tty --keep-going' "$LOG"

  install_env
  stub chezmoi 'case "$1" in git) echo "$REPO" ;; verify) exit 1 ;; esac'
  run_install >"$HOME/out" 2>&1
  check "notices files that were not applied" grep -q "^  - Dotfiles" "$HOME/out"
}

test_install_brew() {
  install_env
  run_install >/dev/null 2>&1
  check "does not reinstall Homebrew" test -z "$(grep 'Homebrew/install' "$LOG")"

  install_env
  mv "$BREW_PREFIX/bin/brew" "$HOME/brew-stub"
  stub curl 'echo "mv \"$HOME/brew-stub\" \"$BREW_PREFIX/bin/brew\""'
  mv "$BIN/chezmoi" "$HOME/chezmoi-stub"
  sed -i '$a [ "$*" != "install chezmoi" ] || mv "$HOME/chezmoi-stub" "$BREW_PREFIX/bin/chezmoi"' "$HOME/brew-stub"
  run_install >/dev/null 2>&1
  check "installs Homebrew" test "$?" = 0 -a -n "$(grep 'Homebrew/install' "$LOG")"
  check "installs chezmoi when the distro has none" grep -qx 'brew install chezmoi' "$LOG"
}

test_install_login() {
  install_env
  stub gh '[ "$1 $2" != "auth status" ] || exit 1; [ -t 0 ] && echo "gh has a terminal" >>"$LOG"'
  run_install >"$HOME/out" 2>&1
  check "reports the login without a terminal" grep -q "^  - GitHub" "$HOME/out"
  check "does not try it" test -z "$(grep '^gh auth login' "$LOG")"

  : >"$LOG"
  python3 -c 'import pty; pty.spawn(["bash", "-c", "bash <$SETUP/install.sh"])' >/dev/null 2>&1
  check "logs in over HTTPS" grep -qx 'gh auth login --hostname github.com --git-protocol https --web' "$LOG"
  check "gives it the terminal" grep -qx 'gh has a terminal' "$LOG"

  install_env
  run_install >/dev/null 2>&1
  check "skips it when logged in" test -z "$(grep '^gh auth login' "$LOG")"
}

# press_ctrl_c <script>: runs it in a terminal and presses Ctrl-C when one of
# its commands prints READY. Like dnf, that command exits normally.
press_ctrl_c() {
  python3 - "$1" <<'EOF'
import os, pty, sys
pid, fd = pty.fork()
if pid == 0:
    os.execvp("bash", ["bash", sys.argv[1]])
output = b""
try:
    while chunk := os.read(fd, 4096):
        if b"READY" not in output and b"READY" in output + chunk:
            os.write(fd, b"\x03")
        output += chunk
except OSError:
    pass
sys.exit(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) % 256)
EOF
}

test_ctrl_c() {
  local list
  for list in brew flatpak-install; do
    printf 'first\nsecond\n' >"$SETUP/config/$list.txt"
  done
  local wait_for_it='trap "exit 1" INT; echo READY; sleep 1; exit 1'

  install_env
  stub timedatectl "$wait_for_it"
  press_ctrl_c "$SETUP/install.sh"
  check "stops install.sh" test "$?" = 130 -a -z "$(grep '^step' "$LOG")"

  install_env
  stub rpm
  stub dnf "case \"\$*\" in *skip-unavailable*) $wait_for_it ;; esac"
  press_ctrl_c "$SETUP/fedora.sh"
  check "stops fedora.sh before it removes packages" test "$?" = 130 -a -z "$(grep '^dnf remove' "$LOG")"

  install_env
  stub dpkg
  stub apt-cache 'echo "  Candidate: 1.0"'
  stub apt-get "case \"\$*\" in *update) $wait_for_it ;; esac"
  press_ctrl_c "$SETUP/ubuntu.sh"
  check "stops ubuntu.sh" test "$?" = 130 -a -z "$(grep '^apt-get .*install' "$LOG")"

  install_env
  stub brew "$wait_for_it"
  press_ctrl_c "$SETUP/brew.sh"
  check "stops brew.sh" test "$?" = 130 -a "$(grep -c '^brew install' "$LOG")" = 1

  install_env
  stub flatpak "case \"\$1\" in info) exit 1 ;; install) $wait_for_it ;; esac"
  press_ctrl_c "$SETUP/flatpak.sh"
  check "stops flatpak.sh" test "$?" = 130 -a "$(grep -c '^flatpak install' "$LOG")" = 1
}

test_install_shell() {
  install_env
  LOGIN_SHELL=/usr/bin/fish run_install >/dev/null 2>&1
  check "keeps a fish login shell" test -z "$(grep '^usermod' "$LOG")"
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
