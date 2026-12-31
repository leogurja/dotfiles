from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

MISE = Path.home() / ".local/bin/mise"


def mise(*arguments: str) -> tuple[str, ...]:
    # From the home directory, because mise stops in a project whose mise.toml is not trusted.
    return ("mise", "--cd", str(Path.home()), *arguments)


class Mise(Formula):
    """From its own installer, so that it can update itself."""

    name = "mise"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self) -> bool:
        return MISE.exists()

    def install(self) -> None:
        sh.run_script("https://mise.run", MISE_INSTALL_PATH=MISE)

    def upgrade(self, cleanup: bool) -> None:
        """Itself, then the tools that it installed."""
        sh.run(*mise("self-update", "--yes"))
        sh.run(*mise("upgrade"))
        if cleanup:
            sh.run(*mise("prune", "--yes"))
