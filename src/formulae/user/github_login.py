from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula


class GithubLogin(Formula):
    """With the token from this login, git needs neither a password nor an SSH key."""

    name = "github-login"
    runtime_dependencies = (DnfPackage("gh"),)

    def installed(self):
        return sh.ok("gh", "auth", "status", "--hostname", "github.com")

    def install(self):
        command = ["gh", "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web"]
        try:
            terminal = open("/dev/tty")
        except OSError:
            raise Failed("there is no terminal, run: gh auth login") from None
        with terminal:
            sh.run(*command, stdin=terminal)

    def uninstall(self):
        sh.run("gh", "auth", "logout", "--hostname", "github.com")
