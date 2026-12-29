from utils import sh

from ..formula import Formula
from .flathub import Flathub


class FlatpakApp(Formula):
    runtime_dependencies = (Flathub(),)

    def __init__(self, name):
        self.name = name

    def installed(self):
        return sh.ok("flatpak", "info", self.name)

    def install(self):
        sh.run("sudo", "flatpak", "install", "-y", "--noninteractive", "flathub", self.name)

    def uninstall(self):
        sh.run("sudo", "flatpak", "uninstall", "-y", "--noninteractive", self.name)
