from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

MISE = Path.home() / ".local/bin/mise"


class Mise(Formula):
    """From its own installer, so that it can update itself."""

    name = "mise"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self):
        return MISE.exists()

    def install(self):
        sh.run_script("https://mise.run", MISE_INSTALL_PATH=MISE)

    def uninstall(self):
        """Leaves the tools it installed, in ~/.local/share/mise."""
        MISE.unlink()
