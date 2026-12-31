from typing import Self

from utils import sh

from ..formula import BatchFormula
from .homebrew import PREFIX, Homebrew


class BrewPackage(BatchFormula):
    """A package of Homebrew, as a package list names it. The upgrade of brew upgrades it.

    One that does more is a class of its own, with its name and without arguments.
    """

    runtime_dependencies = (Homebrew(),)
    batch = "brew packages"
    # What Homebrew calls it, and a package list too, when that is not the name of the formula.
    package_name = ""

    def __init__(self, name: str = "") -> None:
        self.name = name or self.name
        self.package_name = self.package_name or self.name

    def installed(self) -> bool:
        # By its directory, because brew takes half a second to answer. Homebrew
        # keeps what it calls a formula in one place and a cask in the other.
        places = (PREFIX / kind / self.package_name for kind in ("Cellar", "Caskroom"))
        return any(version for place in places for version in place.glob("*"))

    @classmethod
    def install_batch(cls, packages: list[Self]) -> None:
        sh.run("brew", "install", *(package.package_name for package in packages))
