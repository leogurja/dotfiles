"""Everything that can be installed. The packages and apps that are only installed are in the lists in config/.

The dependencies of these formulae are part of the catalog without being listed.
"""

from pathlib import Path

from .brew.claude_code import ClaudeCode
from .brew.package import BrewPackage
from .catalog import Catalog
from .dnf.config import DnfConfig
from .dnf.fwupd import Fwupd
from .dnf.package import DnfPackage
from .dnf.unwanted_packages import UnwantedPackages
from .flatpak.app import FlatpakApp
from .flatpak.flathub import Flathub
from .flatpak.gear_lever import GearLever
from .system.trackpad_pirata import TrackpadPirata
from .tools.mise_tool import MiseTool
from .user.agent_skills import AgentSkills
from .user.dotfiles import Dotfiles
from .user.github_login import GithubLogin
from .user.login_shell import LoginShell

CONFIG = Path(__file__).resolve().parents[2] / "config"


def read_list(name: str) -> list[str]:
    return (CONFIG / name).read_text().split()


def package_lists() -> dict[str, list[str]]:
    """Returns the names of the formulae that come from each list."""
    return {name: read_list(name) for name in ("fedora-install.txt", "brew-install.txt", "flatpak-install.txt")}


def make_catalog() -> Catalog:
    lists = package_lists()
    return Catalog(
        [
            DnfConfig(),
            GithubLogin(),  # right after the dnf packages, because it needs you at the keyboard
            *[DnfPackage(name) for name in lists["fedora-install.txt"]],
            Fwupd(),
            MiseTool("node"),
            ClaudeCode(),
            *[BrewPackage(name) for name in lists["brew-install.txt"]],
            Dotfiles(),
            AgentSkills(),
            LoginShell(),
            TrackpadPirata(),
            Flathub(),
            *[FlatpakApp(name) for name in lists["flatpak-install.txt"]],
            GearLever(),
            UnwantedPackages(read_list("fedora-remove.txt")),
        ]
    )
