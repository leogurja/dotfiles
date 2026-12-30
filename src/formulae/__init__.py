"""Everything that can be installed. Most packages are in the lists in config/.

The dependencies of these formulae are part of the catalog without being listed.
"""

from pathlib import Path

from .catalog import Catalog
from .dnf.config import DnfConfig
from .dnf.package import DnfPackage
from .dnf.unwanted_packages import UnwantedPackages
from .flatpak.app import FlatpakApp
from .flatpak.flathub import Flathub
from .system.trackpad_pirata import TrackpadPirata
from .tools.claude_code import ClaudeCode
from .tools.mise_tool import MiseTool
from .tools.pnpm import Pnpm
from .user.agent_skills import AgentSkills
from .user.dotfiles import Dotfiles
from .user.github_login import GithubLogin
from .user.login_shell import LoginShell

CONFIG = Path(__file__).resolve().parents[2] / "config"


def read_list(name: str) -> list[str]:
    return (CONFIG / name).read_text().split()


def package_lists() -> dict[str, list[str]]:
    """Returns the names of the formulae that come from each list."""
    return {name: read_list(name) for name in ("fedora-install.txt", "flatpak-install.txt")}


def make_catalog() -> Catalog:
    lists = package_lists()
    return Catalog(
        [
            DnfConfig(),
            GithubLogin(),  # right after the dnf packages, because it needs you at the keyboard
            *[DnfPackage(name) for name in lists["fedora-install.txt"]],
            MiseTool("node"),
            MiseTool("witr"),
            Pnpm(),
            ClaudeCode(),
            Dotfiles(),
            AgentSkills(),
            LoginShell(),
            TrackpadPirata(),
            Flathub(),
            *[FlatpakApp(name) for name in lists["flatpak-install.txt"]],
            UnwantedPackages(read_list("fedora-remove.txt")),
        ]
    )
