from pathlib import Path

from utils import sh

from .package import BrewPackage


def mise(*arguments: str) -> tuple[str, ...]:
    # From the home directory, because mise stops in a project whose mise.toml is not trusted.
    return ("mise", "--cd", str(Path.home()), *arguments)


class Mise(BrewPackage):
    """What installs Node.js and other tools."""

    name = "mise"

    def upgrade(self, cleanup: bool) -> None:
        """The tools that it installed."""
        sh.run(*mise("upgrade"))
        if cleanup:
            sh.run(*mise("prune", "--yes"))
