from utils import sh

from ..formula import Formula
from .app import FlatpakApp

APP = FlatpakApp("it.mijorus.gearlever")


class GearLever(Formula):
    """The app that manages the AppImages. As an app, the upgrade of Flatpak upgrades it."""

    name = APP.name
    runtime_dependencies = APP.runtime_dependencies

    def installed(self) -> bool:
        return APP.installed()

    def install(self) -> None:
        APP.install()

    def upgrade(self, cleanup: bool) -> None:
        """The AppImages that it manages."""
        sh.run("flatpak", "run", self.name, "--update", "--all", "--yes")
