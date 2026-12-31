import json
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula

CLAUDE = Path.home() / ".local/bin/claude"


class ClaudeCode(Formula):
    """From its own installer, because the dnf repository lags behind. It updates itself."""

    name = "claude-code"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self) -> bool:
        return CLAUDE.exists()

    def install(self) -> None:
        sh.run_script("https://claude.ai/install.sh")

    def upgrade(self, cleanup: bool) -> None:
        """Itself, then its plugins."""
        sh.run("claude", "update")
        sh.run("claude", "plugin", "marketplace", "update")
        try:
            plugins = json.loads(sh.output("claude", "plugin", "list", "--json"))
        except ValueError:
            raise Failed("could not list the plugins, see: claude plugin list") from None
        for plugin in plugins:
            # Those of a project are updated from it, and the built-in ones with Claude Code.
            if plugin["scope"] == "user" and not plugin["id"].endswith("@builtin"):
                sh.run("claude", "plugin", "update", "--scope", "user", plugin["id"])
