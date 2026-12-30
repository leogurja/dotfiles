from pathlib import Path

from utils import sh

from ..formula import Formula
from .mise import Mise


def mise(*arguments: str) -> tuple[str, ...]:
    # From the home directory, because mise stops in a project whose mise.toml is not trusted.
    return ("mise", "--cd", str(Path.home()), *arguments)


class MiseTool(Formula):
    """The latest version of a tool. ~/.config/mise/config.toml, one of the dotfiles, makes it the default."""

    runtime_dependencies = (Mise(),)

    def __init__(self, name: str) -> None:
        self.name = name

    def installed(self) -> bool:
        return sh.ok(*mise("where", f"{self.name}@latest"))

    def install(self) -> None:
        sh.run(*mise("install", f"{self.name}@latest"))
