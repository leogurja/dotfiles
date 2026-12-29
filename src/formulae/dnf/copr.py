from pathlib import Path

from utils import sh

from ..formula import Formula

REPOS = Path("/etc/yum.repos.d")


class Copr(Formula):
    """A repository made by the community, named owner/project."""

    def __init__(self, name):
        self.name = name

    def installed(self):
        return (REPOS / f"_copr:copr.fedorainfracloud.org:{self.name.replace('/', ':')}.repo").exists()

    def install(self):
        sh.run("sudo", "dnf", "copr", "enable", "-y", self.name)

    def uninstall(self):
        sh.run("sudo", "dnf", "copr", "remove", self.name)
