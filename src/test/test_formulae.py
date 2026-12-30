#!/usr/bin/env python3
"""Tests for the formulae and the command line, with every system command faked."""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cli  # noqa: E402
import formulae  # noqa: E402
import sync_flatpaks  # noqa: E402
from utils import sh  # noqa: E402
from formulae.failed import Failed  # noqa: E402
from formulae.system import trackpad_pirata  # noqa: E402
from formulae.tools import claude_code, mise, pnpm  # noqa: E402
from formulae.tools.mise_tool import MiseTool  # noqa: E402
from formulae.user import agent_skills, github_login, login_shell  # noqa: E402
from formulae.dnf import copr, package, rpm_fusion  # noqa: E402
from formulae.dnf.package import DnfPackage  # noqa: E402
from formulae.user.dotfiles import Dotfiles  # noqa: E402
from formulae.flatpak.flathub import Flathub  # noqa: E402
from formulae.flatpak.app import FlatpakApp  # noqa: E402
from formulae.dnf.unwanted_packages import UnwantedPackages  # noqa: E402


class FakeCommands(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.broken = []  # patterns of commands that fail
        self.outputs = {}  # pattern: what the command prints
        package.brought_as_dependencies.cache_clear()
        for name, fake in (("run", self.run_command), ("ok", self.run_command), ("output", self.command_output)):
            patch = mock.patch.object(sh, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def run_command(self, *command, **options):
        line = " ".join(map(str, command))
        self.calls.append(line)
        return not any(re.search(pattern, line) for pattern in self.broken)

    def command_output(self, *command):
        line = " ".join(map(str, command))
        self.calls.append(line)
        return next((text for pattern, text in self.outputs.items() if re.search(pattern, line)), "")

    def ran(self, pattern):
        return [call for call in self.calls if re.search(pattern, call)]


class Formulae(FakeCommands):
    def test_commands(self):
        """What each simple formula runs to install and to uninstall."""
        cases = [
            (copr.Copr("a/b"), ["sudo dnf copr enable -y a/b"], ["sudo dnf copr remove a/b"]),
            (
                # From the home directory, because mise stops in a project whose mise.toml is not trusted.
                MiseTool("node"),
                [f"mise --cd {Path.home()} install node@latest"],
                [f"mise --cd {Path.home()} uninstall --all node"],
            ),
            (
                FlatpakApp("a.b"),
                ["sudo flatpak install -y --noninteractive flathub a.b"],
                ["sudo flatpak uninstall -y --noninteractive a.b"],
            ),
        ]
        for formula, install, uninstall in cases:
            with self.subTest(formula.name):
                self.calls.clear()
                formula.install()
                self.assertEqual(self.calls, install)
                self.calls.clear()
                formula.uninstall()
                self.assertEqual(self.calls, uninstall)

    def test_mise_tool_is_checked_from_the_home_directory(self):
        self.assertTrue(MiseTool("node").installed())
        self.assertEqual(self.calls, [f"mise --cd {Path.home()} where node@latest"])

    def test_dnf_package(self):
        fish = DnfPackage("fish")
        self.broken = ["rpm -q fish"]
        self.assertFalse(fish.installed())
        self.assertFalse(fish.removable())
        fish.install()
        self.assertTrue(self.ran("^sudo dnf install -y fish$"))
        self.assertFalse(self.ran("mark"))
        self.broken = []
        self.assertTrue(fish.installed())
        fish.uninstall()
        self.assertTrue(self.ran("^sudo rpm -e fish$"))

    def test_dnf_package_that_is_only_a_dependency_is_not_installed_yet(self):
        # dnf autoremove would remove it once nothing else needs it.
        self.outputs = {"repoquery --installed": "fish Dependency\nmake Weak Dependency\ngit User\ncurl Group\n"}
        for name, installed in (("fish", False), ("make", False), ("git", True), ("curl", True), ("other", True)):
            with self.subTest(name):
                self.assertEqual(DnfPackage(name).installed(), installed)
                self.assertTrue(DnfPackage(name).removable())
        self.assertEqual(len(self.ran("repoquery")), 1)  # it is slow
        DnfPackage("fish").install()
        self.assertTrue(self.ran("^sudo dnf mark user -y fish$"))
        self.assertFalse(self.ran("dnf install"))
        self.outputs = {"repoquery --installed": "fish User\n"}
        self.assertTrue(DnfPackage("fish").installed())

    def test_dnf_packages_are_installed_by_one_command(self):
        self.outputs = {"repoquery --installed": "make Dependency\ncurl Dependency\n"}
        self.broken = ["rpm -q (fish|fd-find)$"]
        DnfPackage.install_batch([DnfPackage(name) for name in ("fish", "make", "fd-find", "curl")])
        self.assertEqual(
            self.ran("^sudo"), ["sudo dnf install -y fish fd-find", "sudo dnf mark user -y make curl"]
        )
        self.outputs = {"repoquery --installed": ""}  # it asks dnf again
        self.assertTrue(DnfPackage("make").installed())

    def test_flatpaks_are_installed_by_one_command(self):
        FlatpakApp.install_batch([FlatpakApp("a.b"), FlatpakApp("c.d")])
        self.assertEqual(self.calls, ["sudo flatpak install -y --noninteractive flathub a.b c.d"])

    def test_rpm_fusion(self):
        self.outputs = {"rpm -E %fedora": "44\n"}
        url = "https://mirrors.rpmfusion.org"
        rpm_fusion.RpmFusion().install()
        self.assertEqual(
            self.ran("dnf"),
            [
                f"sudo dnf install -y {url}/free/fedora/rpmfusion-free-release-44.noarch.rpm"
                f" {url}/nonfree/fedora/rpmfusion-nonfree-release-44.noarch.rpm"
            ],
        )
        self.assertTrue(rpm_fusion.RpmFusion().installed())
        self.broken = ["rpm -q rpmfusion-free-release rpmfusion-nonfree-release"]
        self.assertFalse(rpm_fusion.RpmFusion().installed())

    def test_trackpad_pirata(self):
        formula = trackpad_pirata.TrackpadPirata()
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "99-trackpad-pirata.rules"
            with mock.patch.object(trackpad_pirata, "FILE", file):
                self.assertFalse(formula.installed())
                formula.install()
                self.assertEqual(self.calls, [f"sudo tee {file}", "sudo udevadm control --reload"])
                file.write_text("an older version")
                self.assertFalse(formula.installed())
                file.write_text(trackpad_pirata.RULES)
                self.assertTrue(formula.installed())
                self.calls.clear()
                formula.uninstall()
                self.assertEqual(self.calls, [f"sudo rm {file}", "sudo udevadm control --reload"])
        self.assertEqual(trackpad_pirata.FILE, Path("/etc/udev/rules.d/99-trackpad-pirata.rules"))
        # Only the knockoff, which has no vendor name, changes driver.
        rule = trackpad_pirata.RULES.splitlines()[-1]
        for part in ('ACTION=="bind"', 'DRIVER=="magicmouse"', 'ENV{HID_NAME}=="HID 05ac:0265"', "hid-multitouch/bind"):
            self.assertIn(part, rule)

    def test_files_of_root_are_written_quietly(self):
        with mock.patch.object(sh, "run") as run:
            sh.write_as_root(Path("/etc/some.conf"), "text")
        run.assert_called_once_with("sudo", "tee", "/etc/some.conf", input="text", quiet=True)

    def test_unwanted_packages(self):
        formula = UnwantedPackages(["firefox", "libreoffice-*"])
        self.assertTrue(formula.installed())
        self.outputs = {"rpm -qa": "libreoffice-core\n"}
        self.assertFalse(formula.installed())
        formula.install()
        self.assertTrue(self.ran("dnf remove -y firefox libreoffice-\\*"))

    def test_unwanted_packages_cannot_be_brought_back(self):
        self.calls.clear()
        with self.assertRaisesRegex(Failed, "not implemented"):
            UnwantedPackages(["firefox"]).uninstall()
        self.assertEqual(self.calls, [])

    def test_no_unwanted_packages(self):
        # Without patterns, rpm -qa would list every package.
        self.outputs = {"rpm -qa": "bash\n"}
        self.assertTrue(UnwantedPackages([]).installed())
        self.assertEqual(self.calls, [])

    def test_copr_is_installed_when_its_repo_is_there(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(copr, "REPOS", Path(directory)):
            self.assertFalse(copr.Copr("atim/starship").installed())
            (Path(directory) / "_copr:copr.fedorainfracloud.org:atim:starship.repo").touch()
            self.assertTrue(copr.Copr("atim/starship").installed())

    def test_mise_and_pnpm(self):
        self.outputs = {"https://mise.run$": "MISE_SCRIPT", "https://get.pnpm.io/install.sh$": "PNPM_SCRIPT"}
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            with mock.patch.object(mise, "MISE", home / "bin/mise"), mock.patch.object(pnpm, "HOME", home / "pnpm"):
                for formula, file, install in (
                    (mise.Mise(), "bin/mise", f"MISE_INSTALL_PATH={home}/bin/mise sh -c MISE_SCRIPT"),
                    # The dotfiles already add it to PATH.
                    (pnpm.Pnpm(), "pnpm/bin/pnpm", f"PNPM_HOME={home}/pnpm PNPM_NO_MODIFY_PATH=1 sh -c PNPM_SCRIPT"),
                ):
                    with self.subTest(formula.name):
                        self.assertFalse(formula.installed())
                        formula.install()
                        self.assertTrue(self.ran(install), self.calls)
                        (home / file).parent.mkdir(parents=True)
                        (home / file).touch()
                        self.assertTrue(formula.installed())
                        formula.uninstall()
                        self.assertFalse(formula.installed())

    def test_claude_code(self):
        self.outputs = {"https://claude.ai/install.sh$": "CLAUDE_SCRIPT"}
        formula = claude_code.ClaudeCode()
        with tempfile.TemporaryDirectory() as home:
            claude, versions = Path(home) / "claude", Path(home) / "versions"
            with mock.patch.object(claude_code, "CLAUDE", claude), mock.patch.object(claude_code, "VERSIONS", versions):
                self.assertFalse(formula.installed())
                formula.install()
                self.assertTrue(self.ran("sh -c CLAUDE_SCRIPT$"), self.calls)
                versions.mkdir()
                (versions / "1.2.3").touch()
                claude.symlink_to(versions / "1.2.3")
                self.assertTrue(formula.installed())
                formula.uninstall()
                self.assertFalse(formula.installed())
                self.assertEqual(list(Path(home).iterdir()), [])

    def test_github_login(self):
        with mock.patch.object(github_login, "open", mock.mock_open(), create=True) as terminal:
            github_login.GithubLogin().install()
        terminal.assert_called_once_with("/dev/tty")
        self.assertTrue(self.ran("gh auth login --hostname github.com --git-protocol https --web"))

    def test_github_login_without_a_terminal(self):
        with mock.patch.object(github_login, "open", mock.Mock(side_effect=OSError), create=True):
            with self.assertRaisesRegex(Failed, "terminal"):
                github_login.GithubLogin().install()
        self.assertEqual(self.calls, [])

    def test_flathub_is_added_and_enabled(self):
        Flathub().install()
        self.assertTrue(self.ran("remote-add --if-not-exists flathub https"))
        self.assertTrue(self.ran("remote-modify --enable flathub"))

    def test_login_shell(self):
        with tempfile.NamedTemporaryFile() as fish, mock.patch.object(login_shell, "current", lambda: "/bin/bash"):
            self.assertFalse(login_shell.LoginShell().installed())
            with mock.patch.object(login_shell, "FISH", Path(fish.name)):
                login_shell.LoginShell().install()
        self.assertTrue(self.ran(f"usermod -s {fish.name} "))
        with mock.patch.object(login_shell, "current", lambda: "/usr/bin/fish"):
            self.assertTrue(login_shell.LoginShell().installed())
        login_shell.LoginShell().uninstall()
        self.assertTrue(self.ran("usermod -s /bin/bash "))

    def test_missing_fish_is_never_the_login_shell(self):
        with mock.patch.object(login_shell, "FISH", Path("/missing")), self.assertRaises(Failed):
            login_shell.LoginShell().install()
        self.assertEqual(self.calls, [])


class DotfilesTest(FakeCommands):
    def test_clones_only_when_missing(self):
        Dotfiles().install()
        self.assertTrue(self.ran("^chezmoi init leogurja$"))
        self.calls.clear()
        self.outputs = {"rev-parse": "/repo"}
        Dotfiles().install()
        self.assertFalse(self.ran("chezmoi init"))
        self.assertTrue(self.ran("^chezmoi apply --no-tty --keep-going$"))

    def test_installed_when_everything_is_applied(self):
        self.assertFalse(Dotfiles().installed())
        self.outputs = {"rev-parse": "/repo"}
        self.assertTrue(Dotfiles().installed())
        self.broken = ["chezmoi verify"]
        self.assertFalse(Dotfiles().installed())
        self.assertTrue(Dotfiles().removable())

    def test_uninstall_never_loses_work(self):
        for command in ("status --porcelain", "log HEAD --branches --not --remotes", "stash list"):
            with self.subTest(command):
                self.calls.clear()
                self.outputs = {command: "work"}
                with self.assertRaisesRegex(Failed, "GitHub"):
                    Dotfiles().uninstall()
                self.assertFalse(self.ran("purge"))
        self.outputs = {}
        Dotfiles().uninstall()
        self.assertTrue(self.ran("chezmoi purge --force"))

    def test_uninstall_stops_if_git_cannot_tell(self):
        self.broken = ["chezmoi git"]
        with self.assertRaises(Failed):
            Dotfiles().uninstall()
        self.assertFalse(self.ran("purge"))


class AgentSkillsTest(FakeCommands):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        lock = Path(temporary.name) / "lock.json"
        lock.write_text(
            json.dumps(
                {
                    "lastSelectedAgents": ["codex", "claude-code"],
                    "skills": {
                        "tdd": {"sourceUrl": "https://a.git", "commit": "123"},
                        "brag": {"sourceUrl": "https://b.git", "ref": "main"},
                        "pr": {"sourceUrl": "https://a.git", "commit": "123"},
                        "old": {"sourceUrl": "https://c.git"},
                    },
                }
            )
        )
        self.skills = Path(temporary.name) / "skills"
        for name, value in (("LOCK", lock), ("SKILLS", self.skills)):
            patch = mock.patch.object(agent_skills, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.npx = f"mise --cd {Path.home()} exec node@latest -- npx -y skills"

    def have(self, *names):
        for name in names:
            (self.skills / name).mkdir(parents=True)
            (self.skills / name / "SKILL.md").touch()

    def test_installs_what_is_missing_once_for_each_source(self):
        self.have("old")
        agent_skills.AgentSkills().install()
        options = "-g -y -q --no-lockfile --agent codex claude-code --skill"
        self.assertEqual(
            self.calls,
            [
                f"{self.npx} install https://a.git#123 {options} tdd pr",
                f"{self.npx} install https://b.git#main {options} brag",
            ],
        )

    def test_a_source_without_a_version(self):
        self.have("tdd", "brag", "pr")
        agent_skills.AgentSkills().install()
        self.assertTrue(self.ran(r"install https://c\.git -g .* old$"), self.calls)

    def test_installed_only_with_every_skill(self):
        formula = agent_skills.AgentSkills()
        self.have("someone-elses")
        self.assertEqual((formula.installed(), formula.removable()), (False, False))
        self.have("tdd")
        self.assertEqual((formula.installed(), formula.removable()), (False, True))
        self.have("brag", "pr", "old")
        self.assertEqual((formula.installed(), formula.removable()), (True, True))

    def test_uninstall_leaves_the_skills_that_are_not_in_the_lock(self):
        self.have("someone-elses", "tdd", "old")
        agent_skills.AgentSkills().uninstall()
        self.assertEqual(self.calls, [f"{self.npx} remove tdd old -g -y -q"])


class RealCatalog(unittest.TestCase):
    """Does not depend on the packages in the lists, so that editing them breaks no test."""

    def test_dependencies(self):
        for formula, kind, then in (
            (DnfPackage("starship"), "runtime", "atim/starship"),
            (DnfPackage("topgrade"), "runtime", "lilay/topgrade"),
            (DnfPackage("steam"), "runtime", "rpm-fusion"),
            (MiseTool("node"), "runtime", "mise"),
            (mise.Mise(), "install", "curl"),
            (pnpm.Pnpm(), "install", "curl"),
            (claude_code.ClaudeCode(), "install", "curl"),
            (agent_skills.AgentSkills(), "install", "node"),
            (agent_skills.AgentSkills(), "install", "git"),
            (Dotfiles(), "runtime", "chezmoi"),
            (Dotfiles(), "runtime", "git"),
            (github_login.GithubLogin(), "runtime", "gh"),
            (login_shell.LoginShell(), "runtime", "fish"),
            (FlatpakApp("a.b"), "runtime", "flathub"),
            (Flathub(), "runtime", "flatpak"),
        ):
            with self.subTest(formula.name, needs=then):
                dependencies = getattr(formula, f"{kind}_dependencies")
                self.assertIn(then, [dependency.name for dependency in dependencies])

    def test_the_dotfiles_do_not_need_node(self):
        self.assertNotIn("node", [dependency.name for dependency in Dotfiles().dependencies])
        self.assertIn("agent-skills", formulae.make_catalog().names())

    def test_the_package_lists_are_in_the_catalog(self):
        names = formulae.make_catalog().names()
        for file, packages in formulae.package_lists().items():
            with self.subTest(file):
                self.assertLessEqual(set(packages), set(names))

    def test_packages_and_flatpaks_have_a_batch_each(self):
        batches = {}
        for formula in formulae.make_catalog().formulae.values():
            batches.setdefault(formula.batch, set()).add(type(formula))
        del batches[None]
        self.assertEqual(sorted(map(list, batches.values()), key=str), [[DnfPackage], [FlatpakApp]])

    def test_the_login_comes_first_of_what_takes_long(self):
        names = formulae.make_catalog().names()
        for later in ("node", "dotfiles", "flathub"):
            self.assertLess(names.index("github-login"), names.index(later))


class FakeMain(FakeCommands):
    def formula(self, installed, *runtime, removable=None):
        removable = installed if removable is None else removable
        formula = mock.Mock(runtime_dependencies=runtime)
        formula.configure_mock(**{"installed.return_value": installed, "removable.return_value": removable})
        return formula

    def main(
        self,
        *arguments,
        distro="fedora",
        uid=1000,
        lists={},
        leaves=("fd", "gh"),
        terminal=False,
        environment={},
        formulae={},
    ):
        """Returns the exit code or message; what was printed is in self.printed."""
        self.catalog = mock.Mock()
        self.catalog.formulae = {"fd": self.formula(True), "gh": self.formula(False), **formulae}
        self.catalog.names.return_value = ["fd", "gh"]
        self.catalog.leaves.return_value = leaves
        self.catalog.install.return_value = self.catalog.uninstall.return_value = {}
        printed = io.StringIO()
        printed.reconfigure = lambda **options: None
        printed.isatty = lambda: terminal
        with (
            mock.patch.object(cli, "make_catalog", lambda: self.catalog),
            mock.patch.object(cli, "package_lists", lambda: lists),
            mock.patch.object(cli, "distro", lambda: distro),
            mock.patch.object(cli.os, "getuid", lambda: uid),
            mock.patch.object(cli.threading, "Thread"),
            mock.patch.dict(cli.os.environ, {"NO_COLOR": "", **environment}),
            contextlib.redirect_stdout(printed),
            contextlib.redirect_stderr(printed),
        ):
            try:
                return cli.main(list(arguments))
            except SystemExit as error:
                return error.code
            finally:
                self.printed = printed.getvalue()


class CommandLine(FakeMain):
    def test_list(self):
        self.assertEqual(self.main("list"), 0)
        self.assertRegex(self.printed, r"(?m)^installed +fd$")
        self.assertRegex(self.printed, r"(?m)^missing +gh$")
        self.assertEqual(self.calls, [])  # not even sudo

    def test_list_shows_each_package_list_in_one_line(self):
        for names, line in (
            (["fd"], r"installed +some\.txt"),
            (["gh"], r"missing +some\.txt"),
            (["fd", "gh"], r"partially +some\.txt \(missing: gh\)"),
        ):
            with self.subTest(names):
                self.main("list", lists={"some.txt": names})
                self.assertRegex(self.printed, rf"(?m)^{line}$")
                self.assertEqual(len(self.printed.splitlines()), 3 - len(names))

    def test_list_shows_only_leaves_unless_asked_for_all(self):
        self.main("list", leaves=["gh"])
        self.assertRegex(self.printed, r"^missing +gh\n$")
        self.main("list", "all", leaves=["gh"])
        self.assertRegex(self.printed, r"^installed +fd\nmissing +gh\n$")
        # A package list counts all of its packages, even if some are not leaves.
        self.main("list", leaves=["gh"], lists={"some.txt": ["fd", "gh"]})
        self.assertRegex(self.printed, r"^partially +some\.txt \(missing: gh\)\n$")
        self.assertTrue(self.main("list", "nope"))

    def test_status_is_another_name_for_list(self):
        for arguments in ([], ["all"]):
            with self.subTest(arguments):
                self.main("list", *arguments, leaves=["gh"])
                listed = self.printed
                self.assertEqual(self.main("status", *arguments, leaves=["gh"]), 0)
                self.assertEqual(self.printed, listed)
        self.assertEqual(self.calls, [])  # not even sudo

    def test_list_shows_what_is_half_installed(self):
        self.main("list", leaves=["dotfiles"], formulae={"dotfiles": self.formula(False, removable=True)})
        self.assertRegex(self.printed, r"^partially +dotfiles\n$")
        self.main("list", lists={"some.txt": ["fd", "make"]}, formulae={"make": self.formula(False, removable=True)})
        self.assertRegex(self.printed, r"(?m)^partially +some\.txt \(missing: make\)$")

    def test_list_shows_as_missing_what_cannot_run(self):
        mise = self.formula(False)
        node = self.formula(True, mise)
        self.main("list", leaves=["npm"], formulae={"mise": mise, "node": node, "npm": self.formula(True, node)})
        self.assertRegex(self.printed, r"^missing +npm\n$")
        # What is half installed is there.
        mise.removable.return_value = True
        self.main("list", leaves=["npm"], formulae={"mise": mise, "node": node, "npm": self.formula(True, node)})
        self.assertRegex(self.printed, r"^installed +npm\n$")

    def test_list_has_colors_only_in_a_terminal(self):
        self.main("list", terminal=True)
        self.assertRegex(self.printed, r"(?m)^\x1b\[32minstalled *\x1b\[0m fd$")
        self.assertRegex(self.printed, r"(?m)^\x1b\[31mmissing *\x1b\[0m gh$")
        self.main("list", terminal=True, lists={"some.txt": ["fd", "gh"]})
        self.assertRegex(self.printed, r"(?m)^\x1b\[33mpartially *\x1b\[0m some")
        for options in ({"terminal": False}, {"terminal": True, "environment": {"NO_COLOR": "1"}}):
            self.main("list", **options)
            self.assertNotIn("\x1b", self.printed)

    def test_install(self):
        self.assertEqual(self.main("install", "gh"), 0)
        self.catalog.install.assert_called_once_with(["gh"])

    def test_install_everything(self):
        self.main("install")
        self.catalog.install.assert_called_once_with(["fd", "gh"])

    def test_remove(self):
        self.assertEqual(self.main("remove", "fd"), 0)
        self.catalog.uninstall.assert_called_once_with(["fd"])
        self.catalog.install.assert_not_called()

    def test_remove_needs_names(self):
        self.assertTrue(self.main("remove"))
        self.catalog.uninstall.assert_not_called()

    def test_help(self):
        for arguments in (["help"], [], ["--help"]):
            with self.subTest(arguments):
                self.assertFalse(self.main(*arguments, distro="ubuntu"))
                for command in ("list", "install", "remove", "sync-flatpaks", "help"):
                    self.assertRegex(self.printed, rf"(?m)^ +{command}\b")
                self.assertEqual(self.calls, [])
                self.catalog.install.assert_not_called()

    def test_refusals(self):
        self.broken = ["^sudo -v"]
        for arguments, options, reason in (
            (["install", "nope"], {}, "nope"),
            (["remove", "nope"], {}, "nope"),
            (["install"], {"distro": "ubuntu"}, "ubuntu"),
            (["install"], {"uid": 0}, "root"),
            (["install"], {}, "sudo"),
        ):
            with self.subTest(reason):
                self.assertIn(reason, self.main(*arguments, **options))
                self.catalog.install.assert_not_called()
                self.catalog.uninstall.assert_not_called()


class SyncFlatpaks(FakeMain):
    """On a machine with Frog and without Zen, when only Zen and Papers are in the list."""

    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.list = Path(temporary.name) / "flatpak-install.txt"
        self.list.write_text("app.zen\norg.papers\n")
        self.machine = {"org.papers": "flathub", "com.frog": "flathub", "org.fedora": "fedora"}
        self.flathub = {"app.zen": "Zen", "org.papers": "Papers", "com.frog": "Frog"}
        self.terminal = True

    def run_command(self, *command, **options):
        worked = super().run_command(*command, **options)
        if command[:2] == ("flatpak", "info"):
            return command[2] in self.machine
        if command[:3] == ("sudo", "flatpak", "install") and worked:
            self.machine.update(dict.fromkeys(command[6:], "flathub"))
        if command[:3] == ("sudo", "flatpak", "uninstall") and worked:
            del self.machine[command[5]]
        return worked

    def command_output(self, *command):
        super().command_output(*command)
        if command[:2] == ("flatpak", "list"):
            return "".join(f"{app}\t{origin}\n" for app, origin in self.machine.items())
        if command[:2] == ("flatpak", "remote-ls"):
            return "".join(f"{app}\t{name}\n" for app, name in self.flathub.items())
        return "flathub\n" if command[:2] == ("flatpak", "remotes") else ""

    def sync(self, *answers):
        """Gives these answers, one for each question. None closes the input."""
        remaining = iter(answers)

        def answer(question=""):
            given = next(remaining, "too many questions")
            print(question, given)
            if given is None:
                raise EOFError
            self.assertNotEqual(given, "too many questions", question)
            return given

        stdin = mock.Mock(**{"isatty.return_value": self.terminal})
        with (
            mock.patch("builtins.input", answer),
            mock.patch.object(sys, "stdin", stdin),
            mock.patch.object(sync_flatpaks, "LIST", self.list),
        ):
            code = self.main("sync-flatpaks")
        self.assertEqual(list(remaining), [], self.printed)
        return code

    def changed(self):
        return self.ran("^sudo flatpak")

    def assert_nothing_changed(self):
        self.assertEqual(self.ran("^sudo"), [])  # it does not even ask for the password
        self.assertEqual(self.list.read_text(), "app.zen\norg.papers\n")

    def test_follows_the_list(self):
        self.assertEqual(self.sync("r", "i", "y"), 0)
        self.assertEqual(
            self.changed(),
            [
                "sudo flatpak uninstall -y --noninteractive com.frog",
                "sudo flatpak install -y --noninteractive flathub app.zen",
            ],
        )
        self.assertEqual(self.list.read_text(), "app.zen\norg.papers\n")
        self.assertNotIn("commit", self.printed)

    def test_the_list_follows(self):
        self.assertEqual(self.sync("a", "d", "y"), 0)
        self.assertEqual(self.list.read_text(), "com.frog\norg.papers\n")
        self.assertEqual(self.ran("^sudo"), [])  # nothing on the machine needs it
        self.assertRegex(self.printed, f"commit .*{self.list}")

    def test_questions(self):
        self.sync("s", "s")
        self.assertIn(
            "[1/2] Frog (com.frog) is only on this machine\n"
            "  [a]dd to the list, [r]emove from the machine, [s]kip, [q]uit? ",
            self.printed,
        )
        self.assertIn(
            "[2/2] Zen (app.zen) is only in the list\n  [i]nstall, [d]rop from the list, [s]kip, [q]uit? ",
            self.printed,
        )

    def test_nothing_changes_before_the_confirmation(self):
        for answers in (["s", "s"], ["r", "q"], ["r", None], ["r", "i", "n"], ["a", "d", ""], ["r", "i", None]):
            with self.subTest(answers):
                self.assertEqual(self.sync(*answers), 0)
                self.assert_nothing_changed()

    def test_the_confirmation_shows_what_will_change(self):
        self.sync("r", "d", "n")
        self.assertRegex(self.printed, r"(?m)^Remove from this machine: Frog \(com\.frog\)$")
        self.assertRegex(self.printed, r"(?m)^Drop from the list: Zen \(app\.zen\)$")

    def test_no_differences(self):
        self.machine = {"org.papers": "flathub", "app.zen": "flathub"}
        self.assertEqual(self.sync(), 0)
        self.assert_nothing_changed()

    def test_other_answers_ask_again(self):
        self.sync("i", "", "remove", "s", "a", "s")
        self.assert_nothing_changed()

    def test_a_capital_letter_answers_for_the_rest_of_the_same_kind(self):
        self.list.write_text("app.a\napp.b\napp.c\n")
        self.flathub = {name: name for name in ("app.a", "app.b", "app.c", "com.frog", "org.papers")}
        self.assertEqual(self.sync("A", "s", "I", "y"), 0)
        self.assertEqual(self.changed(), ["sudo flatpak install -y --noninteractive flathub app.b app.c"])
        self.assertEqual(self.list.read_text(), "app.a\napp.b\napp.c\ncom.frog\norg.papers\n")

    def test_what_left_flathub_cannot_be_installed_or_added(self):
        # It would make the whole batch fail, here or on the next machine.
        self.list.write_text("app.gone\napp.zen\norg.papers\n")
        self.machine["com.gone"] = "flathub"
        self.assertEqual(self.sync("A", "a", "s", "i", "I", "d", "I", "y"), 0)
        self.assertRegex(self.printed, r"com\.gone is only on this machine, and no longer on Flathub")
        self.assertRegex(self.printed, r"app\.gone is only in the list, and no longer on Flathub")
        self.assertEqual(self.changed(), ["sudo flatpak install -y --noninteractive flathub app.zen"])
        self.assertEqual(self.list.read_text(), "app.zen\ncom.frog\norg.papers\n")

    def test_without_network_nothing_seems_to_have_left_flathub(self):
        self.flathub = {}
        self.sync("a", "i", "n")
        self.assertIn("[1/2] com.frog is only on this machine\n", self.printed)

    def test_failures_are_reported(self):
        self.broken = ["^sudo flatpak"]
        self.assertEqual(self.sync("r", "i", "y"), 1)
        self.assertRegex(self.printed, r"(?m)^  - com\.frog: failed")
        self.assertRegex(self.printed, r"(?m)^  - app\.zen: failed")

    def test_the_list_stays_as_it_was_without_sudo(self):
        self.broken = ["^sudo -v"]
        self.assertIn("sudo", self.sync("a", "i", "y"))
        self.assertEqual(self.changed(), [])
        self.assertEqual(self.list.read_text(), "app.zen\norg.papers\n")

    def test_the_reminder_to_commit_survives_ctrl_c(self):
        with mock.patch.object(FlatpakApp, "install_batch", mock.Mock(side_effect=KeyboardInterrupt)):
            self.assertEqual(self.sync("a", "i", "y"), 130)
        self.assertIn("com.frog", self.list.read_text())
        self.assertRegex(self.printed, f"commit .*{self.list}")

    def test_needs_a_terminal(self):
        self.terminal = False
        self.assertIn("terminal", self.sync())
        self.assert_nothing_changed()


if __name__ == "__main__":
    unittest.main()
