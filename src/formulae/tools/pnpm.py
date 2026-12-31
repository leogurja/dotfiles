from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

HOME = Path.home() / ".local/share/pnpm"


class Pnpm(Formula):
    """From its own installer, and does not need Node.js."""

    name = "pnpm"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self) -> bool:
        return (HOME / "bin/pnpm").exists()

    def install(self) -> None:
        # The dotfiles already add it to PATH, so keep it from editing them.
        sh.run_script("https://get.pnpm.io/install.sh", PNPM_HOME=HOME, PNPM_NO_MODIFY_PATH=1)

    def upgrade(self, cleanup: bool) -> None:
        sh.run("pnpm", "self-update")
