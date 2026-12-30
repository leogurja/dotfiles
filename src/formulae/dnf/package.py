import functools

from utils import sh

from ..formula import Formula
from .copr import Copr
from .rpm_fusion import RpmFusion

# Where the packages that are not in Fedora come from, and get their updates.
REPOSITORIES = {
    "starship": (Copr("atim/starship"),),
    "steam": (RpmFusion(),),
    "topgrade": (Copr("lilay/topgrade"),),
}


@functools.cache  # asking dnf is slow
def brought_as_dependencies():
    """Returns the packages that dnf installed only for other packages, and that autoremove may remove."""
    lines = sh.output("dnf", "repoquery", "--installed", "--qf", "%{name} %{reason}\\n").splitlines()
    return {line.split()[0] for line in lines if line.endswith("Dependency")}


class DnfPackage(Formula):
    batch = "dnf packages"

    def __init__(self, name):
        self.name = name
        self.runtime_dependencies = REPOSITORIES.get(name, ())

    def installed(self):
        return self.removable() and self.name not in brought_as_dependencies()

    def removable(self):
        return sh.ok("rpm", "-q", self.name)

    def install(self):
        self.install_batch([self])

    @classmethod
    def install_batch(cls, packages):
        present = [package.name for package in packages if package.removable()]
        missing = [package.name for package in packages if package.name not in present]
        if missing:
            sh.run("sudo", "dnf", "install", "-y", *missing)
        if present:
            sh.run("sudo", "dnf", "mark", "user", "-y", *present)
        brought_as_dependencies.cache_clear()

    def uninstall(self):
        # Unlike dnf, refuses to remove what other packages need.
        sh.run("sudo", "rpm", "-e", self.name)
