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
    """A package that is only installed. The upgrade of dnf upgrades it."""

    batch = "dnf packages"

    def __init__(self, name: str) -> None:
        self.name = name
        self.runtime_dependencies = REPOSITORIES.get(name, ())

    def installed(self) -> bool:
        return sh.ok("rpm", "-q", self.name)

    @classmethod
    def install_batch(cls, packages: list[Self]) -> None:
        sh.run("sudo", "dnf", "install", "-y", *(package.name for package in packages))
