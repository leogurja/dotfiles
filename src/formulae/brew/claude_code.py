import json

from utils import sh

from ..failed import Failed
from .package import BrewPackage


class ClaudeCode(BrewPackage):
    name = "claude-code"
    # Not claude-code, which Homebrew keeps some versions behind.
    package_name = "claude-code@latest"

    def upgrade(self, cleanup: bool) -> None:
        """Its plugins."""
        sh.run("claude", "plugin", "marketplace", "update")
        try:
            plugins = json.loads(sh.output("claude", "plugin", "list", "--json"))
        except ValueError:
            raise Failed("could not list the plugins, see: claude plugin list") from None
        for plugin in plugins:
            # Those of a project are updated from it, and the built-in ones with Claude Code.
            if plugin["scope"] == "user" and not plugin["id"].endswith("@builtin"):
                sh.run("claude", "plugin", "update", "--scope", "user", plugin["id"])
