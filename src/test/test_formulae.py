#!/usr/bin/env python3
"""Tests for the formulae and the command line, with every system command faked."""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cli  # noqa: E402
import formulae  # noqa: E402
from formulae import package_lists  # noqa: E402
import sync_flatpaks  # noqa: E402
from utils import sh  # noqa: E402
from formulae.catalog import Catalog  # noqa: E402
from formulae.failed import Failed  # noqa: E402
from formulae.formula import BatchFormula  # noqa: E402
from formulae.system import trackpad_pirata  # noqa: E402
from formulae.brew import claude_code, homebrew, mise, package as brew_package  # noqa: E402
from formulae.brew.package import BrewPackage  # noqa: E402
from formulae.tools.mise_tool import MiseTool  # noqa: E402
from formulae.user import agent_skills, github_login, login_shell  # noqa: E402
from formulae.dnf import copr, rpm_fusion  # noqa: E402
from formulae.dnf.fwupd import Fwupd  # noqa: E402
from formulae.flatpak.gear_lever import GearLever  # noqa: E402
from formulae.queue import Queue  # noqa: E402
from formulae.dnf.package import DnfPackage  # noqa: E402
from formulae.user.dotfiles import Dotfiles  # noqa: E402
from formulae.flatpak.flathub import Flathub  # noqa: E402
from formulae.flatpak.app import FlatpakApp  # noqa: E402
from formulae.dnf.unwanted_packages import UnwantedPackages  # noqa: E402


def write_lists(directory: Path, lists: dict[str, list[str]]) -> None:
    """Leaves in the directory only these files of names."""
    for file in directory.iterdir():
        file.unlink()
    for file, names in lists.items():
        (directory / file).write_text("".join(f"{name}\n" for name in names))


class FakeLists(unittest.TestCase):
    """With an empty directory in place of config/, where the package lists are."""

    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.config = Path(temporary.name)
        patch = mock.patch.object(package_lists, "CONFIG", self.config)
        patch.start()
        self.addCleanup(patch.stop)


class FakeCommands(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.broken = []  # patterns of commands that fail
        self.outputs = {}  # pattern: what the command prints
        self.codes = {}  # pattern: the exit code of the command
        fakes = {"run": self.run_or_fail, "ok": self.run_command, "output": self.command_output}
        for name, fake in ({**fakes, "exit_code": self.command_code}).items():
            patch = mock.patch.object(sh, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def run_command(self, *command: str, **options: object) -> bool:
        line = " ".join(map(str, command))
        self.calls.append(line)
        return not any(re.search(pattern, line) for pattern in self.broken)

    def run_or_fail(self, *command: str, check: bool = True, **options: object) -> bool:
        worked = self.run_command(*command, **options)
        if check and not worked:
            raise sh.CommandFailed
        return worked

    def command_output(self, *command: str) -> str:
        line = " ".join(map(str, command))
        self.calls.append(line)
        return next((text for pattern, text in self.outputs.items() if re.search(pattern, line)), "")

    def command_code(self, *command: str, **options: object) -> int:
        line = " ".join(map(str, command))
        self.calls.append(line)
        return next((code for pattern, code in self.codes.items() if re.search(pattern, line)), 0)

    def ran(self, pattern: str) -> list[str]:
        return [call for call in self.calls if re.search(pattern, call)]


class Formulae(FakeCommands):
    def test_commands(self):
        """What each simple formula runs to install."""
        cases = [
            (copr.Copr("a/b"), ["sudo dnf copr enable -y a/b"]),
            # From the home directory, because mise stops in a project whose mise.toml is not trusted.
            (MiseTool("node"), [f"mise --cd {Path.home()} install node@latest"]),
            # Alone, as a batch of one.
            (DnfPackage("fish"), ["sudo dnf install -y fish"]),
            (FlatpakApp("a.b"), ["sudo flatpak install -y --noninteractive flathub a.b"]),
            (BrewPackage("codex"), ["brew install codex"]),
        ]
        for formula, install in cases:
            with self.subTest(formula.name):
                self.calls.clear()
                formula.install()
                self.assertEqual(self.calls, install)

    def test_mise_tool_is_checked_from_the_home_directory(self):
        self.assertTrue(MiseTool("node").installed())
        self.assertEqual(self.calls, [f"mise --cd {Path.home()} where node@latest"])

    def test_dnf_package(self):
        fish = DnfPackage("fish")
        self.broken = ["rpm -q fish"]
        self.assertFalse(fish.installed())
        DnfPackage.install_batch([fish])
        self.assertTrue(self.ran("^sudo dnf install -y fish$"))
        self.broken = []
        self.assertTrue(fish.installed())

    def test_dnf_package_that_dnf_installed_for_another_is_installed(self):
        self.assertTrue(DnfPackage("fish").installed())
        self.assertEqual(self.calls, ["rpm -q fish"])  # it does not ask dnf why it is there

    def test_dnf_packages_are_installed_by_one_command(self):
        DnfPackage.install_batch([DnfPackage(name) for name in ("fish", "fd-find")])
        self.assertEqual(self.calls, ["sudo dnf install -y fish fd-find"])

    def test_flatpaks_are_installed_by_one_command(self):
        FlatpakApp.install_batch([FlatpakApp("a.b"), FlatpakApp("c.d")])
        self.assertEqual(self.calls, ["sudo flatpak install -y --noninteractive flathub a.b c.d"])

    def test_brew_packages_are_installed_by_one_command(self):
        BrewPackage.install_batch([BrewPackage("codex"), BrewPackage("jq")])
        self.assertEqual(self.calls, ["brew install codex jq"])

    def test_the_packages_that_do_more_are_installed_with_the_others_of_their_kind(self):
        self.broken = ["^rpm -q", "^flatpak info"]  # nothing is installed
        brew = homebrew.Homebrew()
        every = [DnfPackage("fish"), Fwupd(), mise.Mise(), claude_code.ClaudeCode(), BrewPackage("codex")]
        catalog = Catalog([*every, FlatpakApp("a.b"), GearLever()])
        with (
            tempfile.TemporaryDirectory() as prefix,
            mock.patch.object(brew_package, "PREFIX", Path(prefix)),
            mock.patch.object(Catalog, "status", lambda catalog, name: "installed" if name == brew.name else "missing"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(Queue.build(catalog, catalog.names()).optimize().run(), {})
        self.assertEqual(
            self.ran("install"),
            [
                "sudo dnf install -y fish fwupd curl file git procps-ng flatpak",
                # By the name that Homebrew gives to Claude Code.
                "brew install mise claude-code@latest codex",
                "sudo flatpak install -y --noninteractive flathub a.b it.mijorus.gearlever",
            ],
        )

    def test_a_command_that_fails_is_a_failure(self):
        self.broken = ["^sudo dnf install", "^sudo flatpak remote-add", "^mise .* install"]
        for action in (
            lambda: DnfPackage.install_batch([DnfPackage("fish")]),
            Flathub().install,
            MiseTool("node").install,
        ):
            with self.assertRaisesRegex(sh.CommandFailed, "see the output above"):
                action()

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
                self.broken = ["udevadm"]  # udev is not running, as in a container
                formula.install()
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

    def test_homebrew(self):
        self.outputs = {"Homebrew/install/HEAD/install.sh$": "BREW_SCRIPT"}
        formula = homebrew.Homebrew()
        with tempfile.TemporaryDirectory() as prefix:
            brew = Path(prefix) / "brew"
            with mock.patch.object(homebrew, "BREW", brew):
                self.assertFalse(formula.installed())
                formula.install()
                # Its installer refuses the sh that runs the other scripts.
                self.assertTrue(self.ran("^env NONINTERACTIVE=1 bash -c BREW_SCRIPT$"), self.calls)
                brew.touch()
                self.assertTrue(formula.installed())

    def test_brew_package_is_installed_when_it_has_a_version(self):
        # Homebrew calls a package a formula or a cask, and keeps each in its place.
        for kind in ("Cellar", "Caskroom"):
            with self.subTest(kind), tempfile.TemporaryDirectory() as prefix:
                with mock.patch.object(brew_package, "PREFIX", Path(prefix)):
                    codex = Path(prefix) / kind / "codex"
                    self.assertFalse(BrewPackage("codex").installed())
                    codex.mkdir(parents=True)
                    self.assertFalse(BrewPackage("codex").installed())
                    (codex / "0.180.0").mkdir()
                    self.assertTrue(BrewPackage("codex").installed())
        self.assertEqual(self.calls, [])  # brew takes half a second to answer

    def test_mise_and_claude_code_are_brew_packages(self):
        for formula, package, version in (
            (mise.Mise(), "mise", "Cellar/mise/2026.12.21"),
            # Not the one that Homebrew keeps some versions behind.
            (claude_code.ClaudeCode(), "claude-code@latest", "Caskroom/claude-code@latest/2.1.358"),
        ):
            with self.subTest(formula.name), tempfile.TemporaryDirectory() as prefix:
                with mock.patch.object(brew_package, "PREFIX", Path(prefix)):
                    self.calls.clear()
                    self.assertFalse(formula.installed())
                    formula.install()
                    self.assertEqual(self.calls, [f"brew install {package}"])
                    self.assertEqual(formula.package_name, package)
                    (Path(prefix) / version).mkdir(parents=True)
                    self.assertTrue(formula.installed())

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
        self.assertTrue(Dotfiles().partially_installed())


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

    def have(self, *names: str) -> None:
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
        self.assertEqual((formula.installed(), formula.partially_installed()), (False, False))
        self.have("tdd")
        self.assertEqual((formula.installed(), formula.partially_installed()), (False, True))
        self.have("brag", "pr", "old")
        self.assertTrue(formula.installed())


class RealCatalog(unittest.TestCase):
    """Does not depend on the packages in the lists, so that editing them breaks no test."""

    def test_dependencies(self):
        for formula, kind, then in (
            (DnfPackage("starship"), "runtime", "atim/starship"),
            (DnfPackage("steam"), "runtime", "rpm-fusion"),
            (MiseTool("node"), "runtime", "mise"),
            (mise.Mise(), "runtime", "brew"),
            (homebrew.Homebrew(), "runtime", "curl"),
            (homebrew.Homebrew(), "runtime", "git"),
            (BrewPackage("codex"), "runtime", "brew"),
            (claude_code.ClaudeCode(), "runtime", "brew"),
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
        for file, packages in package_lists.every().items():
            with self.subTest(file):
                self.assertLessEqual(set(packages), set(names))

    def test_packages_and_flatpaks_have_a_batch_each(self):
        every = formulae.make_catalog().formulae.values()
        kinds = {"dnf packages": DnfPackage, "brew packages": BrewPackage, "flatpaks": FlatpakApp}
        batches = {formula.batch for formula in every if isinstance(formula, BatchFormula)}
        self.assertEqual(batches, set(kinds))
        for formula in every:
            if isinstance(formula, BatchFormula):  # also the ones that are a class of their own
                self.assertIsInstance(formula, kinds[formula.batch])

    def test_the_login_comes_first_of_what_takes_long(self):
        names = formulae.make_catalog().names()
        for later in ("node", "dotfiles", "flathub"):
            self.assertLess(names.index("github-login"), names.index(later))


class PackageLists(FakeLists):
    def test_a_package_list_makes_formulae_of_its_kind(self):
        write_lists(self.config, {"dnf-packages.txt": ["fish", "gh"], "flatpak-apps.txt": ["a.b"]})
        self.assertEqual(package_lists.formulae(package_lists.DNF), [DnfPackage("fish"), DnfPackage("gh")])
        self.assertEqual(package_lists.formulae(package_lists.FLATPAK), [FlatpakApp("a.b")])
        # A file that is not there is a package list without names.
        self.assertEqual(package_lists.formulae(package_lists.BREW), [])
        every = {"dnf-packages.txt": ["fish", "gh"], "brew-packages.txt": [], "flatpak-apps.txt": ["a.b"]}
        self.assertEqual(package_lists.every(), every)

    def test_a_package_that_a_class_of_its_own_installs_is_as_if_it_were_not_in_the_file(self):
        lists = {
            "dnf-packages.txt": ["fish", "fwupd"],
            # What is in a package list is the package, which is not always the name of the formula.
            "brew-packages.txt": ["mise", "codex", "claude-code@latest"],
            "flatpak-apps.txt": ["a.b", "it.mijorus.gearlever"],
        }
        write_lists(self.config, lists)
        only = {"dnf-packages.txt": ["fish"], "brew-packages.txt": ["codex"], "flatpak-apps.txt": ["a.b"]}
        self.assertEqual(package_lists.every(), only)
        self.assertEqual(package_lists.read(package_lists.BREW), lists["brew-packages.txt"])  # the file keeps them
        catalog = formulae.make_catalog()
        for name, kind in (("fwupd", Fwupd), ("mise", mise.Mise), ("claude-code", claude_code.ClaudeCode)):
            self.assertIsInstance(catalog[name], kind)
        self.assertNotIn("claude-code@latest", catalog.names())

    def test_the_unwanted_packages_are_not_a_package_list(self):
        write_lists(self.config, {"unwanted-dnf-packages.txt": ["libreoffice*"]})
        self.assertEqual(package_lists.read(package_lists.UNWANTED), ["libreoffice*"])
        self.assertNotIn("unwanted-dnf-packages.txt", package_lists.every())

    def test_a_package_list_is_written_in_order_and_without_repeats(self):
        package_lists.write(package_lists.FLATPAK, ["org.b", "app.a", "org.b"])
        self.assertEqual((self.config / "flatpak-apps.txt").read_text(), "app.a\norg.b\n")


class FakeMain(FakeLists, FakeCommands):
    names = ("fd", "gh")  # of the formulae in the catalog

    def formula(self, installed: bool, *runtime: mock.Mock, partially: bool = False) -> mock.Mock:
        formula = mock.Mock(runtime_dependencies=runtime, upgrade=None)
        formula.configure_mock(**{"installed.return_value": installed, "partially_installed.return_value": partially})
        return formula

    def main(
        self,
        *arguments: str,
        distro: str = "fedora",
        uid: int = 1000,
        lists: dict[str, list[str]] | None = {},
        leaves: Sequence[str] = ("fd", "gh"),
        terminal: bool = False,
        environment: dict[str, str] = {},
        formulae: dict[str, mock.Mock] = {},
    ) -> int | str | None:
        """Returns the exit code or message; what was printed is in self.printed.

        The package lists are only these. Without lists, they are left as they were.
        """
        if lists is not None:
            write_lists(self.config, lists)
        real = Catalog([])
        real.formulae = {"fd": self.formula(True), "gh": self.formula(False), **formulae}
        for name, formula in real.formulae.items():
            formula.name = name
        self.catalog = mock.Mock(wraps=real)
        self.catalog.names.return_value = list(self.names)
        self.catalog.leaves.return_value = leaves
        self.queue = mock.Mock()
        self.queue.build.return_value.optimize.return_value.run.return_value = {}
        printed = io.StringIO()
        printed.reconfigure = lambda **options: None
        printed.isatty = lambda: terminal
        with (
            mock.patch.object(cli, "make_catalog", lambda: self.catalog),
            mock.patch.object(cli, "Queue", self.queue),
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
            (["fd"], r"installed +dnf-packages\.txt"),
            (["gh"], r"missing +dnf-packages\.txt"),
            (["fd", "gh"], r"partially installed +dnf-packages\.txt \(missing: gh\)"),
        ):
            with self.subTest(names):
                self.main("list", lists={"dnf-packages.txt": names})
                self.assertRegex(self.printed, rf"(?m)^{line}$")
                self.assertEqual(len(self.printed.splitlines()), 3 - len(names))

    def test_list_shows_only_leaves_unless_asked_for_all(self):
        self.main("list", leaves=["gh"])
        self.assertRegex(self.printed, r"^missing +gh\n$")
        self.main("list", "all", leaves=["gh"])
        self.assertRegex(self.printed, r"^installed +fd\nmissing +gh\n$")
        # A package list counts all of its packages, even if some are not leaves.
        self.main("list", leaves=["gh"], lists={"dnf-packages.txt": ["fd", "gh"]})
        self.assertRegex(self.printed, r"^partially installed +dnf-packages\.txt \(missing: gh\)\n$")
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
        self.main("list", leaves=["dotfiles"], formulae={"dotfiles": self.formula(False, partially=True)})
        self.assertRegex(self.printed, r"^partially installed +dotfiles\n$")
        make = self.formula(False, partially=True)
        self.main("list", lists={"dnf-packages.txt": ["fd", "make"]}, formulae={"make": make})
        self.assertRegex(self.printed, r"(?m)^partially installed +dnf-packages\.txt \(missing: make\)$")

    def test_list_shows_what_lacks_something_it_runs_on(self):
        for partially in (False, True):  # what is half installed is not there either
            with self.subTest(partially):
                mise = self.formula(False, partially=partially)
                node = self.formula(True, mise)
                stubs = {"mise": mise, "node": node, "npm": self.formula(True, node)}
                self.main("list", leaves=["node", "npm"], formulae=stubs)
                self.assertRegex(self.printed, r"^missing dependencies node\nmissing dependencies npm\n$")

    def test_list_has_colors_only_in_a_terminal(self):
        self.main("list", terminal=True)
        self.assertRegex(self.printed, r"(?m)^\x1b\[32minstalled *\x1b\[0m fd$")
        self.assertRegex(self.printed, r"(?m)^\x1b\[31mmissing *\x1b\[0m gh$")
        self.main("list", terminal=True, lists={"dnf-packages.txt": ["fd", "gh"]})
        self.assertRegex(self.printed, r"(?m)^\x1b\[33mpartially installed *\x1b\[0m dnf-packages")
        for options in ({"terminal": False}, {"terminal": True, "environment": {"NO_COLOR": "1"}}):
            self.main("list", **options)
            self.assertNotIn("\x1b", self.printed)

    def test_install(self):
        self.assertEqual(self.main("install", "gh"), 0)
        self.queue.build.assert_called_once_with(self.catalog, ["gh"])
        self.queue.build.return_value.optimize.return_value.run.assert_called_once_with()

    def test_install_everything(self):
        self.main("install")
        self.queue.build.assert_called_once_with(self.catalog, ["fd", "gh"])

    def test_help(self):
        for arguments in (["help"], [], ["--help"]):
            with self.subTest(arguments):
                self.assertFalse(self.main(*arguments, distro="ubuntu"))
                for command in ("list", "install", "upgrade", "sync-flatpaks", "help"):
                    self.assertRegex(self.printed, rf"(?m)^ +{command}\b")
                self.assertEqual(self.calls, [])
                self.queue.build.assert_not_called()

    def test_refusals(self):
        self.broken = ["^sudo -v"]
        for arguments, options, reason in (
            (["install", "nope"], {}, "nope"),
            (["install"], {"distro": "ubuntu"}, "ubuntu"),
            (["install"], {"uid": 0}, "root"),
            (["install"], {}, "sudo"),
        ):
            with self.subTest(reason):
                self.assertIn(reason, self.main(*arguments, **options))
                self.queue.build.assert_not_called()


class SyncFlatpaks(FakeMain):
    """On a machine with Frog and without Zen, when only Zen and Papers are in the list."""

    def setUp(self):
        super().setUp()
        self.list = self.config / "flatpak-apps.txt"
        self.list.write_text("app.zen\norg.papers\n")
        self.machine = {"org.papers": "flathub", "com.frog": "flathub", "org.fedora": "fedora"}
        self.flathub = {"app.zen": "Zen", "org.papers": "Papers", "com.frog": "Frog"}
        self.terminal = True

    def run_command(self, *command: str, **options: object) -> bool:
        worked = super().run_command(*command, **options)
        if command[:2] == ("flatpak", "info"):
            return command[2] in self.machine
        if command[:3] == ("sudo", "flatpak", "install") and worked:
            self.machine.update(dict.fromkeys(command[6:], "flathub"))
        if command[:3] == ("sudo", "flatpak", "uninstall") and worked:
            del self.machine[command[5]]
        return worked

    def command_output(self, *command: str) -> str:
        super().command_output(*command)
        if command[:2] == ("flatpak", "list"):
            return "".join(f"{app}\t{origin}\n" for app, origin in self.machine.items())
        if command[:2] == ("flatpak", "remote-ls"):
            return "".join(f"{app}\t{name}\n" for app, name in self.flathub.items())
        return "flathub\n" if command[:2] == ("flatpak", "remotes") else ""

    def sync(self, *answers: str | None) -> int | str | None:
        """Gives these answers, one for each question. None closes the input."""
        remaining = iter(answers)

        def answer(question: str = "") -> str:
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
        ):
            code = self.main("sync-flatpaks", lists=None)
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

    def test_an_app_that_is_a_formula_of_its_own_is_not_a_difference(self):
        # It is not in the package list, which has only the apps that are only installed.
        self.names = ("fd", "com.frog")
        self.assertEqual(self.sync("s"), 0)
        self.assertNotIn("com.frog", self.printed)

    def test_an_app_of_the_list_that_a_class_of_its_own_installs_is_not_a_difference(self):
        self.machine = {"org.papers": "flathub"}
        self.list.write_text("it.mijorus.gearlever\norg.papers\n")
        self.assertEqual(self.sync(), 0)
        self.assertIn("agree", self.printed)
        self.assertEqual(self.ran("flatpak info"), ["flatpak info org.papers"])  # Gear Lever is not even checked

    def test_what_a_class_of_its_own_installs_stays_in_the_list_when_it_changes(self):
        self.list.write_text("it.mijorus.gearlever\napp.zen\norg.papers\n")
        self.assertEqual(self.sync("a", "s", "y"), 0)
        self.assertEqual(self.list.read_text(), "app.zen\ncom.frog\nit.mijorus.gearlever\norg.papers\n")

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
