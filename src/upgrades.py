"""Brings what is installed to its newest version: all that dnf and Flatpak installed, then each formula that can."""

from collections.abc import Callable
from dataclasses import dataclass

from formulae.catalog import Catalog
from formulae.failed import Failed
from utils import sh


@dataclass
class Upgrade:
    """The names are unique, and are the ones used in the command line. upgrade is as in Formula."""

    name: str
    upgrade: Callable[[bool], str | None]
    # The name of the formula that has to be installed for it to run.
    needs: str | None = None
    sudo: bool = False


def dnf(cleanup: bool) -> None:
    """Every package, not only those of the package list."""
    sh.run("sudo", "dnf", "upgrade", "-y")


def flatpak(cleanup: bool) -> None:
    """Everything that is installed for the system, not only the apps of the package list."""
    sh.run("sudo", "flatpak", "update", "--system", "-y", "--noninteractive")
    if cleanup:
        sh.run("sudo", "flatpak", "uninstall", "--system", "--unused", "-y", "--noninteractive")


def every(catalog: Catalog) -> list[Upgrade]:
    """Returns the upgrades in the order to run them, with the formulae in the order of the catalog."""
    of_formulae = [
        Upgrade(formula.name, formula.upgrade, formula.name) for formula in catalog.formulae.values() if formula.upgrade
    ]
    return [Upgrade("dnf", dnf, sudo=True), Upgrade("flatpak", flatpak, "flatpak", sudo=True), *of_formulae]


def names(catalog: Catalog) -> list[str]:
    return [upgrade.name for upgrade in every(catalog)]


def run(
    catalog: Catalog, chosen: list[str], cleanup: bool, ask_for_sudo: Callable[[], None]
) -> tuple[dict[str, str], dict[str, str]]:
    """Runs the upgrades with these names, or all of them, and returns the problems and what is left to do.

    Which ones can run is decided before anything on the machine changes. One
    whose formula is missing is left out without a word, unless it was named.
    After a failure, the rest still runs.
    """
    skipped: dict[str, str] = {}
    upgrades: list[Upgrade] = []
    for upgrade in every(catalog):
        if chosen and upgrade.name not in chosen:
            continue
        status = "installed"
        if upgrade.needs:
            status = catalog.status(upgrade.needs) if upgrade.needs in catalog.formulae else "missing"
        if status == "missing" and not chosen:
            continue
        upgrades.append(upgrade)
        if status != "installed":
            what = "not installed" if status == "missing" else status
            skipped[upgrade.name] = f"skipped, {what}, see: dots install {upgrade.needs}"

    if any(upgrade.sudo for upgrade in upgrades if upgrade.name not in skipped):
        ask_for_sudo()
    problems: dict[str, str] = {}
    left: dict[str, str] = {}
    for upgrade in upgrades:
        reason = skipped.get(upgrade.name)
        if not reason:
            print(f"\n==> Upgrading {upgrade.name}")
            try:
                note = upgrade.upgrade(cleanup)
            except (Failed, sh.CommandFailed) as failure:
                reason = str(failure)
            else:
                if note:
                    left[upgrade.name] = note
        if reason:
            print(f"warning: {upgrade.name}: {reason}")
            problems[upgrade.name] = reason
    return problems, left
