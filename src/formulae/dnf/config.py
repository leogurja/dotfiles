from pathlib import Path

from utils import sh

from ..formula import Formula

FILE = Path("/etc/dnf/dnf.conf")

DEFAULT = """\
# see `man dnf.conf` for defaults and possible options

[main]
"""

CUSTOM = f"""\
{DEFAULT}assumeyes=True
installonly_limit=2
fastestmirror=True
max_parallel_downloads=10
"""


class DnfConfig(Formula):
    name = "dnf-config"

    def installed(self):
        return FILE.exists() and FILE.read_text() == CUSTOM

    def install(self):
        sh.write_as_root(FILE, CUSTOM)

    def uninstall(self):
        sh.write_as_root(FILE, DEFAULT)
