import shutil
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula

CLAUDE = Path.home() / ".local/bin/claude"
VERSIONS = Path.home() / ".local/share/claude"


class ClaudeCode(Formula):
    """From its own installer, because the dnf repository lags behind. It updates itself."""

    name = "claude-code"
    install_dependencies = (DnfPackage("curl"),)

    def installed(self):
        return CLAUDE.exists()

    def install(self):
        sh.run_script("https://claude.ai/install.sh")

    def uninstall(self):
        """Leaves the settings and the history, in ~/.claude and ~/.claude.json."""
        CLAUDE.unlink()  # a link to one of the versions
        shutil.rmtree(VERSIONS, ignore_errors=True)
