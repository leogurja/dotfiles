from typing import Self

from utils import sh

from ..formula import BatchFormula
from .homebrew import PREFIX, Homebrew


class BrewPackage(BatchFormula):
    """A package of Homebrew. The upgrade of brew upgrades it.

    One that does more is a class of its own, with its name and without arguments.
    """

    runtime_dependencies = (Homebrew(),)
    batch = "brew packages"
    # What Homebrew calls it, when that is not the name of the formula.
    package = ""

    def __init__(self, name: str = "") -> None:
        self.name = name or self.name
        self.package = self.package or self.name

    def installed(self) -> bool:
        # By its directory, because brew takes half a second to answer. Homebrew
        # keeps what it calls a formula in one place and a cask in the other.
        return any(version for kind in ("Cellar", "Caskroom") for version in (PREFIX / kind / self.package).glob("*"))

    @classmethod
    def install_batch(cls, formulae: list[Self]) -> None:
        sh.run("brew", "install", *(formula.package for formula in formulae))
