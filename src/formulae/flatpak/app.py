from typing import Self

from utils import sh

from ..formula import BatchFormula
from .flathub import Flathub


class FlatpakApp(BatchFormula):
    """An app that is only installed. The upgrade of Flatpak upgrades it."""

    runtime_dependencies = (Flathub(),)
    batch = "flatpaks"

    def __init__(self, name: str) -> None:
        self.name = name

    def installed(self) -> bool:
        return sh.ok("flatpak", "info", self.name)

    @classmethod
    def install_batch(cls, apps: list[Self]) -> None:
        sh.run("sudo", "flatpak", "install", "-y", "--noninteractive", "flathub", *[app.name for app in apps])
