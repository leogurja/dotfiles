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
    """A package of Fedora. The upgrade of dnf upgrades it.

    One that does more is a class of its own, with its name and without arguments.
    """

    batch = "dnf packages"

    def __init__(self, name: str = "") -> None:
        self.name = name or self.name
        self.runtime_dependencies = REPOSITORIES.get(self.name, ())

    def installed(self) -> bool:
        return sh.ok("rpm", "-q", self.name)

    @classmethod
    def install_batch(cls, packages: list[Self]) -> None:
        sh.run("sudo", "dnf", "install", "-y", *(package.name for package in packages))
