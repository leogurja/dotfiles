from utils import sh

from ..formula import Formula
from .flathub import Flathub


class FlatpakApp(Formula):
    runtime_dependencies = (Flathub(),)
    batch = "flatpaks"

    def __init__(self, name):
        self.name = name

    def installed(self):
        return sh.ok("flatpak", "info", self.name)

    def install(self):
        self.install_batch([self])

    @classmethod
    def install_batch(cls, apps):
        sh.run("sudo", "flatpak", "install", "-y", "--noninteractive", "flathub", *[app.name for app in apps])

    def uninstall(self):
        sh.run("sudo", "flatpak", "uninstall", "-y", "--noninteractive", self.name)
