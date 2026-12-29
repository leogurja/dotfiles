import os

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula
from ..tools.mise_tool import MiseTool

REPO = os.environ.get("DOTFILES_REPO", "leogurja")


def git(*arguments):
    return ("chezmoi", "git", "--", *arguments)


class Dotfiles(Formula):
    """The files in home/, and the agent skills, which chezmoi installs with npx."""

    name = "dotfiles"
    runtime_dependencies = (DnfPackage("git"), DnfPackage("chezmoi"))
    install_dependencies = (MiseTool("node"),)  # for npx, which installs the agent skills

    def cloned(self):
        return sh.output(*git("rev-parse", "--show-toplevel")) != ""

    def installed(self):
        return self.cloned() and sh.ok("chezmoi", "verify")

    def removable(self):
        return self.cloned()

    def install(self):
        if not self.cloned():
            sh.run("chezmoi", "init", REPO)
        # Replaces the files the distro created, such as .bashrc. For a file edited
        # after chezmoi wrote it, keeps the edit and goes on instead of asking.
        sh.run("chezmoi", "apply", "--no-tty", "--keep-going")
        if self.cloned() and not self.installed():
            raise Failed("some files were not applied, see: chezmoi status")

    def uninstall(self):
        """Removes the clone and leaves the files it wrote."""
        unsaved = [
            git("status", "--porcelain"),
            git("log", "HEAD", "--branches", "--not", "--remotes", "--oneline"),  # HEAD may be on no branch
            git("stash", "list"),
        ]
        if not all(sh.ok(*command) for command in unsaved) or any(sh.output(*command) for command in unsaved):
            raise Failed("the clone may have work that is not on GitHub, see: chezmoi git status")
        sh.run("chezmoi", "purge", "--force")
