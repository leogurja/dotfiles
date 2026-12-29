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

    def installed(self):
        return FILE.exists() and FILE.read_text() == RULES

    def install(self):
        sh.write_as_root(FILE, RULES)
        sh.run("sudo", "udevadm", "control", "--reload")

    def uninstall(self):
        sh.run("sudo", "rm", str(FILE))
        sh.run("sudo", "udevadm", "control", "--reload")
