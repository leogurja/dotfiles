"""The package lists: the files in config/ with the packages or apps that are only installed, one kind in each.

What is in them is what the package manager calls each one. A package that a class of
its own installs is as if it were not in the file: the class is the one that counts.
"""

from collections.abc import Iterable
from pathlib import Path

from .brew.package import BrewPackage
from .dnf.package import DnfPackage
from .flatpak.app import FlatpakApp
from .formula import BatchFormula

CONFIG = Path(__file__).resolve().parents[2] / "config"
DNF, BREW, FLATPAK = "dnf-packages.txt", "brew-packages.txt", "flatpak-apps.txt"
# The name of a package list is the one of its file. Each makes formulae of one kind.
KINDS: dict[str, type[BatchFormula]] = {DNF: DnfPackage, BREW: BrewPackage, FLATPAK: FlatpakApp}
# Not a package list: what no machine should have. It is here for being a file of names like them.
UNWANTED = "unwanted-dnf-packages.txt"


def path(file: str) -> Path:
    return CONFIG / file


def read(file: str) -> list[str]:
    """Returns every name in the file, or nothing if it is not there."""
    return path(file).read_text().split() if path(file).exists() else []


def write(file: str, names: Iterable[str]) -> None:
    path(file).write_text("".join(f"{name}\n" for name in sorted(set(names))))


def names(file: str) -> list[str]:
    """Returns the packages of a package list, without those that a class of its own installs."""
    # A package or an app that does more than being installed is a subclass of its kind, created without arguments.
    taken = {subclass().package_name for subclass in KINDS[file].__subclasses__()}
    return [package for package in read(file) if package not in taken]


def formulae(file: str) -> list[BatchFormula]:
    """Returns a formula for each package, named after it."""
    return [KINDS[file](package) for package in names(file)]


def every() -> dict[str, list[str]]:
    """Returns the packages of each package list, which are also the names of their formulae."""
    return {file: names(file) for file in KINDS}
