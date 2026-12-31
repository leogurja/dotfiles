from utils import sh

from .app import FlatpakApp


class GearLever(FlatpakApp):
    """The app that manages the AppImages."""

    name = "it.mijorus.gearlever"

    def upgrade(self, cleanup: bool) -> None:
        """The AppImages that it manages."""
        sh.run("flatpak", "run", self.name, "--update", "--all", "--yes")
