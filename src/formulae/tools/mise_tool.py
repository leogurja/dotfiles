from utils import sh

from ..formula import Formula
from ..brew.mise import Mise, mise


class MiseTool(Formula):
    """The latest version of a tool. ~/.config/mise/config.toml, one of the dotfiles, makes it the default.

    The upgrade of mise upgrades it.
    """

    runtime_dependencies = (Mise(),)

    def __init__(self, name: str) -> None:
        self.name = name

    def installed(self) -> bool:
        return sh.ok(*mise("where", f"{self.name}@latest"))

    def install(self) -> None:
        sh.run(*mise("install", f"{self.name}@latest"))
