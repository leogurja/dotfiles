from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

PREFIX = Path("/home/linuxbrew/.linuxbrew")
BREW = PREFIX / "bin/brew"


class Homebrew(Formula):
    """For what dnf does not have, or gets late."""

    name = "brew"
    # What its documentation asks for, without the compilers: these packages come ready.
    runtime_dependencies = tuple(DnfPackage(name) for name in ("curl", "file", "git", "procps-ng"))

    def installed(self) -> bool:
        return BREW.exists()

    def install(self) -> None:
        # Its installer only runs in bash, and with this variable asks nothing.
        url = "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"
        sh.run_script(url, shell="bash", NONINTERACTIVE=1)

    def upgrade(self, cleanup: bool) -> None:
        """Itself, then everything that it installed, not only the packages of the package list."""
        sh.run("brew", "update")
        sh.run("brew", "upgrade")
        if cleanup:
            sh.run("brew", "cleanup")
