import os

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula

REPO = os.environ.get("DOTFILES_REPO", "leogurja")


class Dotfiles(Formula):
    """The files in home/."""

    name = "dotfiles"
    runtime_dependencies = (DnfPackage("git"), DnfPackage("chezmoi"))

    def cloned(self) -> bool:
        return sh.output("chezmoi", "git", "--", "rev-parse", "--show-toplevel") != ""

    def installed(self) -> bool:
        return self.cloned() and sh.ok("chezmoi", "verify")

    def partially_installed(self) -> bool:
        return self.cloned()

    def install(self) -> None:
        if not self.cloned():
            sh.run("chezmoi", "init", REPO)
        # Replaces the files the distro created, such as .bashrc. For a file edited
        # after chezmoi wrote it, keeps the edit and goes on instead of asking.
        # It fails when it keeps an edit, which has a better reason below.
        sh.run("chezmoi", "apply", "--no-tty", "--keep-going", check=False)
        if self.cloned() and not self.installed():
            raise Failed("some files were not applied, see: chezmoi status")
