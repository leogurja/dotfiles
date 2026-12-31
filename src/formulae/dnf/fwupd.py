from utils import sh

from .package import DnfPackage

# How fwupdmgr exits when the metadata is already fresh, or when nothing has an update.
NOTHING_TO_DO = 2


class Fwupd(DnfPackage):
    """What checks for updates of firmware."""

    name = "fwupd"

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
