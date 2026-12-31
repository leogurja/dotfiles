#!/usr/bin/env python3
"""Runs install.sh from scratch in a container, with short package lists, then an upgrade.

    ./src/test/container.py     (needs podman, takes several minutes)

There is no terminal and sudo asks for no password, so this does not cover the
sudo prompt, the GitHub login or Ctrl-C.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
HEAVY = {"distrobox", "gamescope", "podman-compose", "python3-devel", "steam", "steam-devices"}
HEAVY_FORMULAE = ("GearLever(),",)  # in the catalog, without being in a list
EXPECTED_OF_UPGRADE = {"fwupd"}  # its daemon does not start in a container
IMAGE = "registry.fedoraproject.org/fedora:44"
TOOLS = "node npx pnpm brew claude codex fish cloc fd gh mise rg starship chezmoi witr".split()
THEMES = {"org.gtk.Gtk3theme.Breeze", "org.gtk.Gtk3theme.Adwaita-dark"}  # tiny flatpaks that need no runtime
EXPECTED = {"github-login"}  # it cannot work in a container

name = f"dotfiles-test-{os.getpid()}"
logs = Path(tempfile.mkdtemp(prefix="dotfiles-test-"))
failed = False
EXEC = ["exec", "-i", "-u", "tester", "-w", "/home/tester", "-e", "USER=tester"]
EXEC += ["-e", "DOTFILES_REPO=file:///home/tester/dotfiles"]
EXEC += ["-e", "DOTFILES_ARCHIVE=file:///home/tester/dotfiles.tar.gz"]


def podman(*arguments: str, check: bool = False, **options: Any) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["podman", *arguments], capture_output=True, text=True, **options)
    if check and result.returncode != 0:
        sys.exit(f"podman {arguments[0]} failed: {result.stderr}")
    return result


def as_user(*command: str, **options: Any) -> subprocess.CompletedProcess[str]:
    return podman(*EXEC, name, *command, **options)


def check(description: str, passed: object, details: str = "") -> None:
    global failed
    failed = failed or not passed
    print(f"  ok    {description}" if passed else f"  FAIL  {description}: {details[-500:]}", flush=True)


def check_command(description: str, *command: str) -> None:
    result = as_user(*command)
    check(description, result.returncode == 0, result.stdout + result.stderr)


def install(log: str) -> tuple[str, set[str]]:
    """Runs install.sh as `curl | bash` does and returns its log and what failed."""
    print(f"log in {logs / log}", flush=True)
    with open(logs / log, "w") as file:
        script = (ROOT / "install.sh").read_text()
        command = ["podman", *EXEC, name, "bash"]
        subprocess.run(command, input=script, stdout=file, stderr=subprocess.STDOUT, text=True)
    text = (logs / log).read_text()
    check("finishes", re.search(r"^(Finished|All done)", text, re.M), text)
    return text, set(re.findall(r"^  - (.*?): ", text, re.M)) - EXPECTED


def copy_repo(target: Path) -> None:
    """A copy of the working tree, committed, so that chezmoi can clone it."""
    files = subprocess.run(
        ["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True, text=True, check=True
    )
    for file in filter(None, files.stdout.split("\0")):
        if (ROOT / file).exists():
            (target / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / file, target / file, follow_symlinks=False)
    packages = target / "config/fedora-install.txt"
    packages.write_text("\n".join(name for name in packages.read_text().split() if name not in HEAVY))
    (target / "config/flatpak-install.txt").write_text("".join(f"{theme}\n" for theme in sorted(THEMES)))
    catalog = target / "src/formulae/__init__.py"
    for formula in HEAVY_FORMULAE:
        if formula not in catalog.read_text():
            sys.exit(f"{formula} is not in the catalog to be left out")
        catalog.write_text(catalog.read_text().replace(formula, ""))
    git = ["git", "-C", target, "-c", "user.name=test", "-c", "user.email=test@localhost"]
    subprocess.run([*git, "init", "-q", "-b", "master"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "test"], check=True)


def test():
    text, problems = install("1.log")
    check("has no unexpected problem", not problems, str(problems))
    check("does not show the files it writes", "max_parallel_downloads" not in text, text)
    for tool in TOOLS:
        check_command(f"{tool} works in fish", "fish", "-lc", f"{tool} --version")
    check_command("node and gh work in an interactive bash", "bash", "-ic", "node --version && gh --version")
    check_command("node works in an interactive fish", "fish", "-ic", "node --version")
    check_command("dots runs the command line", "fish", "-lc", "dots list")
    check_command("replaces the distro's .bashrc", "cmp", "dotfiles/home/dot_bashrc", ".bashrc")
    check_command("applies every dotfile", "fish", "-lc", "chezmoi verify")
    skills = json.loads((ROOT / "home/dot_agents/dot_skill-lock.json").read_text())["skills"]
    installed = as_user("ls", ".agents/skills").stdout.split()
    check("installs every skill", set(installed) == set(skills), str(set(skills) ^ set(installed)))
    user = as_user("getent", "passwd", "tester").stdout
    check("fish is the login shell", user.strip().endswith("/fish"), user)
    check_command("fish is a valid login shell", "grep", "-qx", "/usr/bin/fish", "/etc/shells")
    for theme in THEMES:
        check_command(f"installs {theme}", "flatpak", "info", theme)
    installs = [set(line.split(", ")) for line in re.findall(r"^==> Installing (.+)$", text, re.M)]
    check("installs the packages at once", any({"gh", "fd-find", "starship", "flatpak"} <= i for i in installs), text)
    check("installs the brew packages at once", {"mise", "claude-code", "codex", "pnpm", "witr"} in installs, str(installs))
    check("installs the flatpaks at once", THEMES in installs, str(installs))

    as_user("bash", "-c", "echo '# local edit' >>.bashrc")
    as_user("bash", "-c", "echo '# new version' >>.local/share/chezmoi/home/dot_config/starship.toml")
    text, problems = install("2.log")
    check("only reports the local edit", problems == {"dotfiles"}, str(problems))
    check_command("keeps it", "grep", "-qx", "# local edit", ".bashrc")
    check_command("still applies the other dotfiles", "grep", "-qx", "# new version", ".config/starship.toml")
    installs = re.findall(r"^==> Installing (.+)$", text, re.M)
    check("installs nothing again", {"dotfiles"} <= set(installs) <= {"dotfiles", *EXPECTED}, str(installs))
    listed = as_user("fish", "-lc", "dots list all").stdout
    found = re.findall(r"^(installed|partially installed|missing dependencies|missing) +(\S+)", listed, re.M)
    others = {name: status for status, name in found if status != "installed"}
    expected = {"dotfiles": "partially installed", "github-login": "missing"}
    check("lists only those as not installed", len(found) > 10 and others == expected, listed)

    result = as_user("fish", "-lc", "dots upgrade", input="")
    text = result.stdout + result.stderr
    (logs / "upgrade.log").write_text(text)
    print(f"log in {logs / 'upgrade.log'}", flush=True)
    check("the upgrade finishes", re.search(r"^(Finished|All done)", text, re.M), text)
    problems = set(re.findall(r"^  - (.*?): ", text, re.M)) - EXPECTED_OF_UPGRADE
    check("the upgrade has no unexpected problem", not problems, str(problems))
    upgraded = re.findall(r"^==> Upgrading (.+)$", text, re.M)
    expected = ["dnf", "flatpak", "fwupd", "brew", "mise", "claude-code", "agent-skills"]
    check("upgrades what is installed, and goes on after a failure", upgraded == expected, str(upgraded))
    changed = as_user("git", "-C", ".local/share/chezmoi", "status", "--porcelain").stdout.splitlines()
    # The lock file of the skills is committed if it changes, and nothing else is.
    check("leaves the other changes of the repo alone", changed == [" M home/dot_config/starship.toml"], str(changed))


containerfile = f"""
FROM {IMAGE}
RUN dnf install -y systemd sudo curl python3
RUN useradd -m -s /bin/bash tester && echo 'tester ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/tester
CMD ["/sbin/init"]
"""
with tempfile.TemporaryDirectory() as temporary:
    source = Path(temporary) / "repo"  # the directory above is not readable in the container
    copy_repo(source)
    podman("build", "-t", "dotfiles-test", "-", input=containerfile, check=True)
    try:
        limits = ["--memory=6g", "--cpus=6"]
        volume = ["-v", f"{source}:/src:ro,Z"]
        podman("run", "-d", "--name", name, "--systemd=always", *limits, *volume, "dotfiles-test", check=True)
        as_user("cp", "-r", "/src", "dotfiles", check=True)
        as_user("tar", "-czf", "dotfiles.tar.gz", "--exclude=.git", "dotfiles", check=True)
        test()
    finally:
        podman("rm", "-f", name)
sys.exit(failed)
