from utils import sh

from ..formula import Formula
from .package import DnfPackage

PACKAGE = DnfPackage("fwupd")
# How fwupdmgr exits when the metadata is already fresh, or when nothing has an update.
NOTHING_TO_DO = 2


class Fwupd(Formula):
    """What checks for updates of firmware. As a package, the upgrade of dnf upgrades it."""

    name = PACKAGE.name
    runtime_dependencies = PACKAGE.runtime_dependencies

    def installed(self) -> bool:
        return PACKAGE.installed()

    def install(self) -> None:
        PACKAGE.install()

    def upgrade(self, cleanup: bool) -> str | None:
        """Only shows the updates of firmware: applying one is hard to undo, and may need a reboot."""
        if sh.exit_code("fwupdmgr", "refresh") not in (0, NOTHING_TO_DO):
            raise sh.CommandFailed
        found = sh.exit_code("fwupdmgr", "get-updates")
        if found == 0:
            return "there are updates of firmware, apply them with: fwupdmgr update"
        if found != NOTHING_TO_DO:
            raise sh.CommandFailed
        return None
