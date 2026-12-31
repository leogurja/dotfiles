from typing import Self

from utils import sh

from ..formula import BatchFormula
from .copr import Copr
from .rpm_fusion import RpmFusion

# Where the packages that are not in Fedora come from, and get their updates.
REPOSITORIES = {
    "starship": (Copr("atim/starship"),),
    "steam": (RpmFusion(),),
}


class DnfPackage(BatchFormula):
    """A package of Fedora, as a package list names it. The upgrade of dnf upgrades it.

    One that does more is a class of its own, with its name and without arguments.
    """

    batch = "dnf packages"
    # What dnf calls it, and a package list too, when that is not the name of the formula.
    package_name = ""

    def __init__(self, name: str = "") -> None:
        self.name = name or self.name
        self.package_name = self.package_name or self.name
        self.runtime_dependencies = REPOSITORIES.get(self.package_name, ())

    def installed(self) -> bool:
        return sh.ok("rpm", "-q", self.package_name)

    @classmethod
    def install_batch(cls, packages: list[Self]) -> None:
        sh.run("sudo", "dnf", "install", "-y", *(package.package_name for package in packages))
