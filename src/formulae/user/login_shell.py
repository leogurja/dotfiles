import os
import pwd
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula

FISH = Path("/usr/bin/fish")


def current() -> str:
    return pwd.getpwuid(os.getuid()).pw_shell


class LoginShell(Formula):
    name = "login-shell"
    runtime_dependencies = (DnfPackage("fish"),)

    def installed(self) -> bool:
        return current().endswith("/fish")

    def install(self) -> None:
        if not FISH.exists():
            raise Failed(f"{FISH} does not exist")
        sh.run("sudo", "usermod", "-s", str(FISH), pwd.getpwuid(os.getuid()).pw_name)
