from pathlib import Path

from utils import sh

from ..formula import Formula

FILE = Path("/etc/udev/rules.d/99-trackpad-pirata.rules")
RULES = Path(__file__).with_name(FILE.name).read_text()


class TrackpadPirata(Formula):
    """A udev rule for a knockoff Apple Magic Trackpad, which only works with another driver.

    It applies when the trackpad is connected, so connect it again after installing.
    """

    name = "trackpad-pirata"

    def installed(self) -> bool:
        return FILE.exists() and FILE.read_text() == RULES

    def install(self) -> None:
        sh.write_as_root(FILE, RULES)
        # Where udev is not running, as in a container, there is nothing to reload: it reads the rules when it starts.
        sh.run("sudo", "udevadm", "control", "--reload", check=False)
