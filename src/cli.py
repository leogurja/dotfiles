#!/usr/bin/env python3
"""The command line, which the fish function dots runs. On a machine without the repo, use install.sh."""

import argparse
import os
import platform
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import sync_flatpaks
import upgrades
from formulae import make_catalog, package_lists
from formulae.catalog import Catalog
from formulae.queue import Queue
from formulae.tools import mise, pnpm
from utils import sh

# Green, yellow and red.
COLORS = {"installed": 32, "partially installed": 33, "missing dependencies": 33, "missing": 31}


def distro() -> str:
    return platform.freedesktop_os_release()["ID"]


def ask_for_sudo() -> None:
    """Asks for the password once and keeps it valid until the end."""
    if not sh.run("sudo", "-v", check=False):
        sys.exit("error: sudo is required")

    def keep_alive() -> None:
        while True:
            time.sleep(50)
            subprocess.run(["sudo", "-n", "true"], stdin=subprocess.DEVNULL, capture_output=True)

    threading.Thread(target=keep_alive, daemon=True).start()


def make_parser(upgrade_names: list[str]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dots", description="Sets up a Fedora machine.")
    commands = parser.add_subparsers(dest="command", metavar="command")
    show = commands.add_parser(
        "list", aliases=["status"], help="show what is installed, without the dependencies of other formulae"
    )
    show.add_argument("what", nargs="?", choices=["all"], help="show the dependencies too")
    install = commands.add_parser("install", help="install formulae and what they depend on (default: everything)")
    install.add_argument("names", nargs="*", metavar="formula")
    upgrade = commands.add_parser("upgrade", help="bring what is installed to its newest version (default: everything)")
    upgrade.add_argument("names", nargs="*", metavar="upgrade", help=f"one of: {', '.join(upgrade_names)}")
    upgrade.add_argument("--no-cleanup", action="store_true", help="keep what the upgrades leave unused")
    commands.add_parser(
        "sync-flatpaks", help="ask what to do with the apps that are only in the package list or only here"
    )
    commands.add_parser("help", help="show this message")
    return parser


def show_list(catalog: Catalog, shown: list[str]) -> None:
    """Shows a line for each of the names in shown, except that those from a package list share one."""
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # end quietly in: list | head
    colored = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    lists = package_lists()
    list_of = {name: file for file, names in lists.items() for name in names}
    # A list goes where its first formula would be.
    for line in dict.fromkeys(list_of.get(name, name) for name in shown):
        statuses = {name: catalog.status(name) for name in lists.get(line, [line])}
        found = set(statuses.values())
        details = ""
        if len(found) > 1:  # only a package list
            found = {"partially installed"}
            details = f" (missing: {', '.join(name for name in statuses if statuses[name] != 'installed')})"
        status = found.pop()
        word = f"{status:20}"
        print(f"\033[{COLORS[status]}m{word}\033[0m {line}{details}" if colored else f"{word} {line}{details}")


def report(problems: dict[str, str], success: str, left: dict[str, str] = {}) -> int:
    """Shows how it ended, with what is left for the user to do, and returns the exit code."""
    if problems:
        print("\nFinished, but with problems:")
        for name, reason in problems.items():
            print(f"  - {name}: {reason}")
    else:
        print(f"\n{success}")
    if left:
        print("\nLeft for you:")
        for name, what in left.items():
            print(f"  - {name}: {what}")
    return 1 if problems else 0


def main(arguments: list[str]) -> int:
    catalog = make_catalog()
    upgrade_names = upgrades.names(catalog)
    parser = make_parser(upgrade_names)
    options = parser.parse_args(arguments)
    if options.command in (None, "help"):
        parser.print_help()
        return 0
    if distro() != "fedora":
        sys.exit(f"error: only Fedora is supported, this is {distro()}")
    if os.getuid() == 0:
        sys.exit("error: run it as your user, not as root")

    # Keep our lines in order with those of the commands, even in a log file.
    sys.stdout.reconfigure(line_buffering=True)
    # The shell configuration that does this may not be there yet.
    path = [Path.home() / ".local/share/mise/shims", mise.MISE.parent, pnpm.HOME / "bin"]
    os.environ["PATH"] = ":".join([*map(str, path), os.environ["PATH"]])

    try:
        if options.command in ("list", "status"):
            show_list(catalog, catalog.names() if options.what == "all" else catalog.leaves())
            return 0
        if options.command == "sync-flatpaks":
            problems = sync_flatpaks.sync(ask_for_sudo, catalog.names())
            return 0 if problems is None else report(problems, "All done.")
        if options.command == "upgrade":
            unknown = set(options.names) - set(upgrade_names)
            if unknown:
                known = ", ".join(upgrade_names)
                sys.exit(f"error: unknown upgrade {', '.join(sorted(unknown))}, choose from: {known}")
            problems, left = upgrades.run(catalog, options.names, not options.no_cleanup, ask_for_sudo)
            return report(problems, "All done.", left)
        unknown = set(options.names) - set(catalog.names())
        if unknown:
            sys.exit(f"error: unknown formula {', '.join(sorted(unknown))}, see: {parser.prog} list")
        ask_for_sudo()
        problems = Queue.build(catalog, options.names or catalog.names()).optimize().run()
    except KeyboardInterrupt:
        return 130

    return report(problems, "All done. Log out and back in if the login shell changed.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
