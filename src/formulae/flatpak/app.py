from typing import Self

from utils import sh

from ..formula import BatchFormula
from .flathub import Flathub


class FlatpakApp(BatchFormula):
    """An app of Flathub, as a package list names it. The upgrade of Flatpak upgrades it.

    One that does more is a class of its own, with its name and without arguments.
    """

    runtime_dependencies = (Flathub(),)
    batch = "flatpaks"
    # What Flatpak calls it, and a package list too, when that is not the name of the formula.
    package_name = ""

    def __init__(self, name: str = "") -> None:
        self.name = name or self.name
        self.package_name = self.package_name or self.name

    def installed(self) -> bool:
        return sh.ok("flatpak", "info", self.package_name)

    @classmethod
    def install_batch(cls, apps: list[Self]) -> None:
        sh.run("sudo", "flatpak", "install", "-y", "--noninteractive", "flathub", *[app.package_name for app in apps])
