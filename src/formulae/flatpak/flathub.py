from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"


class Flathub(Formula):
    name = "flathub"
    runtime_dependencies = (DnfPackage("flatpak"),)

    def installed(self) -> bool:
        return "flathub" in sh.output("flatpak", "remotes", "--system", "--columns=name").split()

    def install(self) -> None:
        sh.run("sudo", "flatpak", "remote-add", "--if-not-exists", "flathub", URL)
        # Fedora may ship it disabled.
        sh.run("sudo", "flatpak", "remote-modify", "--enable", "flathub")
