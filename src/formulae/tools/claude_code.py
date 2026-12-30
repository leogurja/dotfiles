from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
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
