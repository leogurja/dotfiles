"""Settles, app by app, the differences between the package list of Flatpaks and this machine."""

import sys
from collections.abc import Callable, Collection

from formulae import package_lists
from formulae.catalog import Catalog
from formulae.flatpak.app import FlatpakApp
from formulae.queue import Queue
from utils import sh

LIST = package_lists.FLATPAK

EXTRA = {"a": "[a]dd to the list", "r": "[r]emove from the machine", "s": "[s]kip", "q": "[q]uit"}
MISSING = {"i": "[i]nstall", "d": "[d]rop from the list", "s": "[s]kip", "q": "[q]uit"}
SUMMARY = {
    "r": "Remove from this machine",
    "i": "Install",
    "a": "Add to the list",
    "d": "Drop from the list",
}


def sync(ask_for_sudo: Callable[[], None], formulae: Collection[str]) -> dict[str, str] | None:
    """Asks everything, then makes the changes and returns the problems, or None if there was nothing to do.

    An app with the name of one of these formulae is one of the catalog, even if it is not in the package list.
    """
    if not sys.stdin.isatty():
        sys.exit("error: sync-flatpaks asks questions, so it needs a terminal")
    listed = package_lists.read(LIST)
    installed = table("list", "--app", "--columns=application,origin")
    known = {*listed, *formulae}
    extra = [app for app, origin in installed.items() if origin == "flathub" and app not in known]
    missing = [app for app in package_lists.names(LIST) if not FlatpakApp(app).installed()]
    if not extra and not missing:
        print("The package list and this machine agree.")
        return None

    # With -a, because without it the apps that are no longer maintained are left out.
    titles = table("remote-ls", "--system", "-a", "--columns=application,name", "flathub")
    try:
        chosen = ask(extra, missing, titles)
    except EOFError:
        chosen = None
    if not chosen:
        print("\nNothing was changed.")
        return None

    if chosen["r"] or chosen["i"]:
        ask_for_sudo()
    list_changed = chosen["a"] or chosen["d"]
    if list_changed:
        package_lists.write(LIST, {*listed, *chosen["a"]} - {*chosen["d"]})
    try:
        problems = remove(chosen["r"])
        return {**problems, **Queue.build(Catalog(map(FlatpakApp, chosen["i"])), chosen["i"]).optimize().run()}
    finally:  # even after Ctrl-C
        if list_changed:
            print(f"\nThe package list changed, remember to commit {package_lists.path(LIST)}")


def remove(apps: list[str]) -> dict[str, str]:
    """Removes the apps from the machine, one at a time, and returns the problems, by app."""
    problems = {}
    for app in apps:
        print(f"\n==> Removing {app}")
        try:
            sh.run("sudo", "flatpak", "uninstall", "-y", "--noninteractive", app)
        except sh.CommandFailed as failure:
            print(f"warning: {app}: {failure}")
            problems[app] = str(failure)
    return problems


def table(*arguments: str) -> dict[str, str]:
    """Returns the two columns that flatpak shows, as a dictionary."""
    return dict(line.partition("\t")[::2] for line in sh.output("flatpak", *arguments).splitlines())


def ask(extra: list[str], missing: list[str], titles: dict[str, str]) -> dict[str, list[str]] | None:
    """Returns the apps by the letter of their answer, or None to change nothing."""
    chosen = {letter: [] for letter in (*SUMMARY, "s")}

    def describe(app: str) -> str:
        return f"{titles[app]} ({app})" if titles.get(app) else app

    print("A capital letter also answers for the rest of the same kind.")
    number = 0
    for apps, place, choices in ((extra, "on this machine", EXTRA), (missing, "in the list", MISSING)):
        for_the_rest = None
        for app in apps:
            number += 1
            question = f"\n[{number}/{len(extra) + len(missing)}] {describe(app)} is only {place}"
            options = choices
            if titles and app not in titles:
                # Installing it would make the whole batch fail, here or on the next machine.
                question += ", and no longer on Flathub"
                options = {letter: text for letter, text in choices.items() if letter not in "ai"}
            letter = for_the_rest
            if letter not in options:
                print(question)
                answer = ""
                while answer.lower() not in options:
                    answer = input(f"  {', '.join(options.values())}? ").strip()
                letter = answer.lower()
                if answer != letter:
                    for_the_rest = letter
            if letter == "q":
                return None
            chosen[letter].append(app)

    if not any(chosen[letter] for letter in SUMMARY):
        return None
    print()
    for letter, text in SUMMARY.items():
        if chosen[letter]:
            print(f"{text}: {', '.join(map(describe, chosen[letter]))}")
    return chosen if input("Proceed? [y/N] ").strip().lower() in ("y", "yes") else None
