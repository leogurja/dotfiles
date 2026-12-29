from utils import sh

from ..failed import Failed
from ..formula import Formula


class UnwantedPackages(Formula):
    """Installing it removes the packages."""

    name = "unwanted-packages"

    def __init__(self, patterns):
        self.patterns = patterns

    def installed(self):
        # Without patterns, rpm would list every package.
        return not self.patterns or sh.output("rpm", "-qa", *self.patterns) == ""

    def install(self):
        sh.run("sudo", "dnf", "remove", "-y", *self.patterns)
        sh.run("sudo", "dnf", "autoremove", "-y")

    def uninstall(self):
        # The patterns match more than what was removed, such as every libreoffice-* package.
        raise Failed("not implemented")
