"""Everything that can be installed. The packages and apps that are only installed are in the package lists.

The dependencies of these formulae are part of the catalog without being listed.
"""

from . import package_lists
from .brew.claude_code import ClaudeCode
from .catalog import Catalog
from .dnf.config import DnfConfig
from .dnf.fwupd import Fwupd
from .dnf.unwanted_packages import UnwantedPackages
from .flatpak.flathub import Flathub
from .flatpak.gear_lever import GearLever
from .system.trackpad_pirata import TrackpadPirata
from .tools.mise_tool import MiseTool
from .user.agent_skills import AgentSkills
from .user.dotfiles import Dotfiles
from .user.github_login import GithubLogin
from .user.login_shell import LoginShell


def make_catalog() -> Catalog:
    return Catalog(
        [
            DnfConfig(),
            GithubLogin(),  # right after the dnf packages, because it needs you at the keyboard
            *package_lists.formulae(package_lists.DNF),
            Fwupd(),
            MiseTool("node"),
            ClaudeCode(),
            *package_lists.formulae(package_lists.BREW),
            Dotfiles(),
            AgentSkills(),
            LoginShell(),
            TrackpadPirata(),
            Flathub(),
            *package_lists.formulae(package_lists.FLATPAK),
            GearLever(),
            UnwantedPackages(package_lists.read(package_lists.UNWANTED)),
        ]
    )
