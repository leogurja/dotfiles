#!/usr/bin/env python3
"""The command line, which the fish function dots runs. On a machine without the repo, use install.sh."""

import argparse
import functools
import os
import platform
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import sync_flatpaks
from formulae import make_catalog, package_lists
from formulae.tools import mise, pnpm
from utils import sh

COLORS = {"installed": 32, "partially": 33, "missing": 31}  # green, yellow and red


def distro():
    return platform.freedesktop_os_release()["ID"]


def ask_for_sudo():
    """Asks for the password once and keeps it valid until the end."""
    if not sh.run("sudo", "-v"):
        sys.exit("error: sudo is required")

    def keep_alive():
        while True:
            time.sleep(50)
            subprocess.run(["sudo", "-n", "true"], stdin=subprocess.DEVNULL, capture_output=True)

    threading.Thread(target=keep_alive, daemon=True).start()


def make_parser():
    parser = argparse.ArgumentParser(prog="dots", description="Sets up a Fedora machine.")
    commands = parser.add_subparsers(dest="command", metavar="command")
    show = commands.add_parser(
        "list", aliases=["status"], help="show what is installed, without the dependencies of other formulae"
    )
    show.add_argument("what", nargs="?", choices=["all"], help="show the dependencies too")
    install = commands.add_parser("install", help="install formulae and what they depend on (default: everything)")
    install.add_argument("names", nargs="*", metavar="formula")
    remove = commands.add_parser("remove", help="remove formulae that nothing else needs")
    remove.add_argument("names", nargs="+", metavar="formula")
    commands.add_parser(
        "sync-flatpaks", help="ask what to do with the apps that are only in the package list or only here"
    )
    commands.add_parser("help", help="show this message")
    return parser


def show_list(formulae, shown):
    """Shows a line for each of the names in shown, except that those from a package list share one."""
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # end quietly in: list | head
    colored = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    lists = package_lists()
    list_of = {name: file for file, names in lists.items() for name in names}
    # A list goes where its first formula would be.

    @functools.cache
    def status_of(formula):
        # Without what it runs on, it does not work.
        if any(status_of(dependency) == "missing" for dependency in formula.runtime_dependencies):
            return "missing"
        if formula.installed():
            return "installed"
        return "partially" if formula.removable() else "missing"

    for line in dict.fromkeys(list_of.get(name, name) for name in shown):
        statuses = {name: status_of(formulae[name]) for name in lists.get(line, [line])}
        found = set(statuses.values())
        status = found.pop() if len(found) == 1 else "partially"
        missing = [name for name in statuses if statuses[name] != "installed"]
        details = f" (missing: {', '.join(missing)})" if line in lists and status == "partially" else ""
        word = f"{status:10}"
        print(f"\033[{COLORS[status]}m{word}\033[0m {line}{details}" if colored else f"{word} {line}{details}")


def report(problems, success):
    """Shows how it ended and returns the exit code."""
    if problems:
        print("\nFinished, but with problems:")
        for name, reason in problems.items():
            print(f"  - {name}: {reason}")
        return 1
    print(f"\n{success}")
    return 0


def main(arguments):
    parser = make_parser()
    options = parser.parse_args(arguments)
    if options.command in (None, "help"):
        parser.print_help()
        return 0
    if distro() != "fedora":
        sys.exit(f"error: only Fedora is supported, this is {distro()}")
    if os.getuid() == 0:
        sys.exit("error: run it as your user, not as root")

    formulae = make_catalog()
    # Keep our lines in order with those of the commands, even in a log file.
    sys.stdout.reconfigure(line_buffering=True)
    # The shell configuration that does this may not be there yet.
    path = [Path.home() / ".local/share/mise/shims", mise.MISE.parent, pnpm.HOME / "bin"]
    os.environ["PATH"] = ":".join([*map(str, path), os.environ["PATH"]])

    try:
        if options.command in ("list", "status"):
            show_list(formulae.formulae, formulae.names() if options.what == "all" else formulae.leaves())
            return 0
        if options.command == "sync-flatpaks":
            problems = sync_flatpaks.sync(ask_for_sudo)
            return 0 if problems is None else report(problems, "All done.")
        unknown = set(options.names) - set(formulae.names())
        if unknown:
            sys.exit(f"error: unknown formula {', '.join(sorted(unknown))}, see: {parser.prog} list")
        ask_for_sudo()
        if options.command == "install":
            problems = formulae.install(options.names or formulae.names())
        else:
            problems = formulae.uninstall(options.names)
    except KeyboardInterrupt:
        return 130

    return report(problems, "All done. Log out and back in if the login shell changed.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
