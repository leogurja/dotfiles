from utils import sh

from ..formula import Formula


class UnwantedPackages(Formula):
    """Installing it removes the packages."""

    name = "unwanted-packages"

    def __init__(self, patterns: list[str]) -> None:
        self.patterns = patterns

    def installed(self) -> bool:
        # Without patterns, rpm would list every package.
        return not self.patterns or sh.output("rpm", "-qa", *self.patterns) == ""

    def install(self) -> None:
        sh.run("sudo", "dnf", "remove", "-y", *self.patterns)
        sh.run("sudo", "dnf", "autoremove", "-y")
