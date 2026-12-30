from pathlib import Path

from utils import sh

from ..formula import Formula

REPOS = Path("/etc/yum.repos.d")


class Copr(Formula):
    """A repository made by the community, named owner/project."""

    def __init__(self, name: str) -> None:
        self.name = name

    def installed(self) -> bool:
        return (REPOS / f"_copr:copr.fedorainfracloud.org:{self.name.replace('/', ':')}.repo").exists()

    def install(self) -> None:
        sh.run("sudo", "dnf", "copr", "enable", "-y", self.name)
