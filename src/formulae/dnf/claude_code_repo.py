from pathlib import Path

from utils import sh

from ..formula import Formula

FILE = Path("/etc/yum.repos.d/claude-code.repo")

# From https://code.claude.com/docs/en/setup#install-with-linux-package-managers
CONTENT = """\
[claude-code]
name=Claude Code
baseurl=https://downloads.claude.ai/claude-code/rpm/stable
enabled=1
gpgcheck=1
gpgkey=https://downloads.claude.ai/keys/claude-code.asc
"""


class ClaudeCodeRepo(Formula):
    name = "claude-code-repo"

    def installed(self):
        return FILE.exists() and FILE.read_text() == CONTENT

    def install(self):
        sh.write_as_root(FILE, CONTENT)

    def uninstall(self):
        sh.run("sudo", "rm", str(FILE))
