import shutil
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

HOME = Path.home() / ".local/share/pnpm"


class Pnpm(Formula):
    """From its own installer, and does not need Node.js."""

    name = "pnpm"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self):
        return (HOME / "bin/pnpm").exists()

    def install(self):
        # The dotfiles already add it to PATH, so keep it from editing them.
        sh.run_script("https://get.pnpm.io/install.sh", PNPM_HOME=HOME, PNPM_NO_MODIFY_PATH=1)

    def uninstall(self):
        """Also removes the global packages, which only work with it."""
        shutil.rmtree(HOME)
