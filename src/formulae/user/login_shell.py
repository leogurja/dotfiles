import os
import pwd
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula

FISH = Path("/usr/bin/fish")


def current():
    return pwd.getpwuid(os.getuid()).pw_shell


class LoginShell(Formula):
    name = "login-shell"
    runtime_dependencies = (DnfPackage("fish"),)

    def installed(self):
        return current().endswith("/fish")

    def install(self):
        if not FISH.exists():
            raise Failed(f"{FISH} does not exist")
        self.change(FISH)

    def uninstall(self):
        self.change("/bin/bash")

    def change(self, shell):
        sh.run("sudo", "usermod", "-s", str(shell), pwd.getpwuid(os.getuid()).pw_name)
