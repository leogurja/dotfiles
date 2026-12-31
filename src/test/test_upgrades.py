#!/usr/bin/env python3
"""Tests for the upgrades and their command, with every system command faked."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cli  # noqa: E402
import formulae  # noqa: E402
import upgrades  # noqa: E402
from formulae.brew.claude_code import ClaudeCode  # noqa: E402
from formulae.brew.homebrew import Homebrew  # noqa: E402
from formulae.brew.mise import Mise  # noqa: E402
from formulae.brew.package import BrewPackage  # noqa: E402
from formulae.catalog import Catalog  # noqa: E402
from formulae.dnf.fwupd import Fwupd  # noqa: E402
from formulae.dnf.package import DnfPackage  # noqa: E402
from formulae.failed import Failed  # noqa: E402
from formulae.flatpak.app import FlatpakApp  # noqa: E402
from formulae.flatpak.gear_lever import GearLever  # noqa: E402
from formulae.formula import Formula  # noqa: E402
from formulae.tools.mise_tool import MiseTool  # noqa: E402
from formulae.user import agent_skills  # noqa: E402
from test_formulae import FakeCommands, FakeMain  # noqa: E402
from utils import sh  # noqa: E402

MISE = f"mise --cd {Path.home()}"
NPX = f"{MISE} exec node@latest -- npx -y skills"
GEAR_LEVER = "it.mijorus.gearlever"


class Commands(FakeCommands):
    def test_commands(self):
        """What each simple upgrade runs, and what only the cleanup adds."""
        cases = [
            (upgrades.dnf, ["sudo dnf upgrade -y"], []),
            (
                upgrades.flatpak,
                ["sudo flatpak update --system -y --noninteractive"],
                ["sudo flatpak uninstall --system --unused -y --noninteractive"],
            ),
            (Homebrew().upgrade, ["brew update", "brew upgrade"], ["brew cleanup"]),
            # Not mise, which the upgrade of brew upgrades.
            (Mise().upgrade, [f"{MISE} upgrade"], [f"{MISE} prune --yes"]),
            (GearLever().upgrade, [f"flatpak run {GEAR_LEVER} --update --all --yes"], []),
        ]
        for upgrade, always, cleanup in cases:
            for cleaning in (False, True):
                with self.subTest(always[0], cleanup=cleaning):
                    self.calls.clear()
                    self.assertIsNone(upgrade(cleaning))
                    self.assertEqual(self.calls, always + cleanup * cleaning)

    def test_a_command_that_fails_is_a_failure(self):
        self.broken = ["dnf upgrade", "flatpak update", "brew update", "mise .* upgrade", "marketplace", "gearlever"]
        for upgrade in (
            upgrades.dnf,
            upgrades.flatpak,
            Homebrew().upgrade,
            Mise().upgrade,
            ClaudeCode().upgrade,
            GearLever().upgrade,
        ):
            with self.assertRaises(sh.CommandFailed):
                upgrade(True)
        self.assertFalse(self.ran("brew upgrade|prune|plugin list|uninstall"))  # nothing after what failed

    def test_what_has_no_newer_version_of_its_own_has_no_upgrade(self):
        # dnf, Homebrew and Flatpak upgrade the packages and the apps, and mise its tools.
        for formula in (DnfPackage("fwupd"), BrewPackage("pnpm"), FlatpakApp(GEAR_LEVER), MiseTool("node")):
            with self.subTest(formula.name):
                self.assertIsNone(formula.upgrade)

    def test_fwupd_and_gear_lever_are_installed_as_a_package_and_an_app(self):
        for formula, check, install in (
            (Fwupd(), "rpm -q fwupd", "sudo dnf install -y fwupd"),
            (
                GearLever(),
                f"flatpak info {GEAR_LEVER}",
                f"sudo flatpak install -y --noninteractive flathub {GEAR_LEVER}",
            ),
        ):
            with self.subTest(formula.name):
                self.calls.clear()
                self.assertTrue(formula.installed())
                formula.install()
                self.assertEqual(self.calls, [check, install])
        self.assertEqual([dependency.name for dependency in GearLever().runtime_dependencies], ["flathub"])

    def test_fwupd_only_shows_the_firmware(self):
        self.assertRegex(Fwupd().upgrade(True), "fwupdmgr update$")
        self.assertEqual(self.calls, ["fwupdmgr refresh", "fwupdmgr get-updates"])

    def test_fwupd_with_nothing_to_do(self):
        # fwupdmgr exits with 2 when the metadata is fresh, and when nothing has an update.
        self.codes = {"fwupdmgr": 2}
        self.assertIsNone(Fwupd().upgrade(True))
        self.assertEqual(self.calls, ["fwupdmgr refresh", "fwupdmgr get-updates"])

    def test_fwupd_that_cannot_check(self):
        for broken in ("refresh", "get-updates"):
            with self.subTest(broken):
                self.codes = {broken: 1}
                with self.assertRaises(sh.CommandFailed):
                    Fwupd().upgrade(True)

    def test_claude_code_updates_the_plugins_of_the_user(self):
        plugins = [
            {"id": "flags@builtin", "scope": "user"},
            {"id": "review@official", "scope": "user"},
            {"id": "deploy@official", "scope": "project"},
        ]
        self.outputs = {"plugin list": json.dumps(plugins)}
        ClaudeCode().upgrade(True)
        self.assertEqual(
            self.calls,
            [
                "claude plugin marketplace update",
                "claude plugin list --json",
                "claude plugin update --scope user review@official",
            ],
        )

    def test_claude_code_whose_plugins_cannot_be_listed(self):
        with self.assertRaisesRegex(Failed, "claude plugin list"):
            ClaudeCode().upgrade(True)


class AgentSkills(FakeCommands):
    """On a machine whose lock file is the same as the dotfile, when a skill has a newer version."""

    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.lock = Path(temporary.name) / ".skill-lock.json"
        self.lock.write_text("old")
        self.newer = "new"  # what the update leaves in the lock file, if it writes one
        self.outputs = {"chezmoi source-path": "/repo/home/dot_agents/dot_skill-lock.json\n"}
        patch = mock.patch.object(agent_skills, "MACHINE_LOCK", self.lock)
        patch.start()
        self.addCleanup(patch.stop)

    def run_command(self, *command: str, **options: object) -> bool:
        worked = super().run_command(*command, **options)
        if "update" in command and worked and self.newer is not None:
            self.lock.write_text(self.newer)
        return worked

    def upgrade(self) -> str | None:
        return agent_skills.AgentSkills().upgrade(True)

    def test_a_lock_file_that_changes_is_saved_and_committed(self):
        left = self.upgrade()
        self.assertEqual(
            self.calls,
            [
                f"chezmoi verify {self.lock}",
                f"{NPX} update -g -y",
                f"chezmoi re-add {self.lock}",
                f"chezmoi source-path {self.lock}",
                # Only the lock file, whatever else has changed in the repo.
                "chezmoi git -- commit -m Update the agent skills -- /repo/home/dot_agents/dot_skill-lock.json",
            ],
        )
        self.assertRegex(left, "chezmoi git push$")

    def test_nothing_is_saved_when_no_skill_changes(self):
        self.newer = "old"
        self.assertIsNone(self.upgrade())
        self.assertFalse(self.ran("re-add|commit"))

    def test_a_lock_file_that_already_differed_is_not_saved(self):
        # Saving it would also save a skill that was installed only to try it.
        self.broken = ["chezmoi verify"]
        with self.assertRaisesRegex(Failed, f"already differed from the dotfile, see: chezmoi diff {self.lock}"):
            self.upgrade()
        self.assertTrue(self.ran("skills update"))
        self.assertFalse(self.ran("re-add|commit"))
        # Unless the update changes nothing, which leaves nothing to save.
        self.assertIsNone(self.upgrade())

    def test_failures(self):
        for broken in ("skills update", "git -- commit"):
            with self.subTest(broken):
                self.lock.write_text("old")
                self.broken = [broken]
                with self.assertRaisesRegex(sh.CommandFailed, "output above"):
                    self.upgrade()
        self.broken = []
        self.outputs = {}
        self.calls.clear()
        self.lock.write_text("old")
        with self.assertRaisesRegex(Failed, "was not found"):
            self.upgrade()
        self.assertFalse(self.ran("commit"))

    def test_without_a_lock_file(self):
        self.lock.unlink()
        self.newer = None
        self.assertIsNone(self.upgrade())
        self.assertFalse(self.ran("re-add|commit"))


class Recorder:
    """An upgrade that only remembers how it ran."""

    def __init__(self, fails: Exception | None = None, left: str | None = None) -> None:
        self.fails = fails
        self.left = left
        self.ran_with: list[bool] = []

    def __call__(self, cleanup: bool) -> str | None:
        self.ran_with.append(cleanup)
        if self.fails:
            raise self.fails
        return self.left


class Thing(Formula):
    def __init__(self, name: str, status: str = "installed", *runtime: Formula, upgrade: object = None) -> None:
        self.name = name
        self.status = status
        self.runtime_dependencies = runtime
        self.upgrade = upgrade

    def installed(self) -> bool:
        return self.status == "installed"

    def partially_installed(self) -> bool:
        return self.status == "partially installed"

    def install(self) -> None: ...


class Every(unittest.TestCase):
    def test_dnf_and_flatpak_then_the_formulae_in_the_order_of_the_catalog(self):
        mise, skills = Recorder(), Recorder()
        catalog = Catalog([Thing("fish"), Thing("mise", upgrade=mise), Thing("agent-skills", upgrade=skills)])
        self.assertEqual(
            upgrades.every(catalog),
            [
                upgrades.Upgrade("dnf", upgrades.dnf, sudo=True),
                upgrades.Upgrade("flatpak", upgrades.flatpak, "flatpak", sudo=True),
                upgrades.Upgrade("mise", mise, "mise"),
                upgrades.Upgrade("agent-skills", skills, "agent-skills"),
            ],
        )
        self.assertEqual(upgrades.names(catalog), ["dnf", "flatpak", "mise", "agent-skills"])

    def catalog(self, packages: list[str], brew: list[str], apps: list[str]) -> Catalog:
        lists = {"fedora-install.txt": packages, "brew-install.txt": brew, "flatpak-install.txt": apps}
        with mock.patch.object(formulae, "package_lists", lambda: lists):
            return formulae.make_catalog()

    def test_the_real_catalog(self):
        """Does not depend on the packages in the lists, so that editing them breaks no test."""
        names = ["dnf", "flatpak", "fwupd", "brew", "mise", "claude-code", "agent-skills", GEAR_LEVER]
        for lists in (([], [], []), (["fish"], ["codex"], ["a.b"])):  # what is only installed adds no upgrade
            catalog = self.catalog(*lists)
            self.assertEqual(upgrades.names(catalog), names)
            for upgrade in upgrades.every(catalog):
                with self.subTest(upgrade.name):
                    self.assertTrue(upgrade.needs is None or upgrade.needs in catalog.names())

    def test_the_formulae_of_their_own_are_not_in_the_package_lists(self):
        # Twice in the catalog, they would be two different formulae with one name.
        listed = {name for names in formulae.package_lists().values() for name in names}
        self.assertFalse(listed & {"fwupd", "mise", "claude-code", GEAR_LEVER})


class Run(unittest.TestCase):
    def setUp(self):
        self.things: list[Thing] = []
        self.upgrades: list[upgrades.Upgrade] = []

    def have(self, name: str, status: str | None = "installed", sudo: bool = False, **result: object) -> Recorder:
        """Adds an upgrade, and returns how it ran. Without a status, it needs no formula."""
        recorder = Recorder(**result)
        if status:
            runs_on = [Thing("runtime", "missing")] if status == "missing dependencies" else []
            self.things.append(Thing(name, status.replace("missing dependencies", "installed"), *runs_on))
        self.upgrades.append(upgrades.Upgrade(name, recorder, name if status else None, sudo))
        return recorder

    def run_upgrades(
        self, *names: str, cleanup: bool = True, sudo: object = None
    ) -> tuple[dict[str, str], dict[str, str]]:
        """Returns the problems and what is left; what was printed is in self.printed."""
        self.sudo = mock.Mock(side_effect=sudo)
        printed = io.StringIO()
        with mock.patch.object(upgrades, "every", lambda catalog: self.upgrades), contextlib.redirect_stdout(printed):
            try:
                return upgrades.run(Catalog(self.things), list(names), cleanup, self.sudo)
            finally:
                self.printed = printed.getvalue()

    def test_runs_in_order_and_returns_what_is_left(self):
        dnf, mise = self.have("dnf", None, left="reboot"), self.have("mise")
        self.assertEqual(self.run_upgrades(), ({}, {"dnf": "reboot"}))
        self.assertEqual(self.printed, "\n==> Upgrading dnf\n\n==> Upgrading mise\n")
        self.assertEqual((dnf.ran_with, mise.ran_with), ([True], [True]))

    def test_only_the_named_ones(self):
        dnf, mise = self.have("dnf", None), self.have("mise")
        self.run_upgrades("mise", cleanup=False)
        self.assertEqual((dnf.ran_with, mise.ran_with), ([], [False]))

    def test_what_is_missing_is_left_out_without_a_word(self):
        pnpm, flatpak = self.have("pnpm", "missing", sudo=True), self.have("flatpak", sudo=True)
        self.things.pop()  # not even in the catalog
        self.have("dnf", None)
        self.assertEqual(self.run_upgrades(), ({}, {}))
        self.assertEqual(pnpm.ran_with + flatpak.ran_with, [])
        self.assertEqual(self.printed, "\n==> Upgrading dnf\n")
        self.sudo.assert_not_called()

    def test_what_is_missing_is_a_problem_when_named(self):
        pnpm = self.have("pnpm", "missing")
        self.have("dnf", None)
        problems, _ = self.run_upgrades("pnpm")
        self.assertEqual(problems, {"pnpm": "skipped, not installed, see: dots install pnpm"})
        self.assertEqual(pnpm.ran_with, [])
        self.assertEqual(self.printed, "warning: pnpm: skipped, not installed, see: dots install pnpm\n")

    def test_what_is_there_but_incomplete_is_skipped_with_the_reason(self):
        for names in ([], ["agent-skills", "node"]):
            with self.subTest(names):
                self.setUp()
                skills = self.have("agent-skills", "partially installed")
                node = self.have("node", "missing dependencies")
                problems, _ = self.run_upgrades(*names)
                self.assertEqual(
                    problems,
                    {
                        "agent-skills": "skipped, partially installed, see: dots install agent-skills",
                        "node": "skipped, missing dependencies, see: dots install node",
                    },
                )
                self.assertEqual(skills.ran_with + node.ran_with, [])

    def test_the_rest_runs_after_a_failure(self):
        self.have("dnf", None, fails=sh.CommandFailed())
        self.have("agent-skills", fails=Failed("the lock file differed"))
        mise = self.have("mise")
        problems, _ = self.run_upgrades()
        self.assertEqual(problems, {"dnf": "failed, see the output above", "agent-skills": "the lock file differed"})
        self.assertEqual(mise.ran_with, [True])
        self.assertIn("warning: dnf: failed, see the output above\n", self.printed)

    def test_sudo_is_asked_once_before_anything_runs(self):
        dnf, flatpak = self.have("dnf", None, sudo=True), self.have("flatpak", sudo=True)
        self.run_upgrades(sudo=lambda: self.assertEqual(dnf.ran_with, []))
        self.sudo.assert_called_once_with()
        self.assertEqual((dnf.ran_with, flatpak.ran_with), ([True], [True]))

    def test_sudo_is_not_asked_when_nothing_needs_it(self):
        self.have("dnf", None, sudo=True)
        self.have("flatpak", "partially installed", sudo=True)
        self.have("mise")
        self.run_upgrades("flatpak", "mise")
        self.sudo.assert_not_called()


class UpgradeCommand(FakeMain):
    def upgrade(self, *arguments: str, problems: dict[str, str] = {}, left: dict[str, str] = {}) -> int | str | None:
        mise = self.formula(True)
        mise.upgrade = mock.Mock()
        with mock.patch.object(cli.upgrades, "run", return_value=(problems, left)) as self.runner:
            return self.main("upgrade", *arguments, formulae={"mise": mise})

    def test_upgrade_everything(self):
        self.assertEqual(self.upgrade(), 0)
        self.runner.assert_called_once_with(self.catalog, [], True, cli.ask_for_sudo)
        self.assertEqual(self.printed, "\nAll done.\n")

    def test_upgrade_some_without_cleanup(self):
        self.assertEqual(self.upgrade("mise", "dnf", "--no-cleanup"), 0)
        self.runner.assert_called_once_with(self.catalog, ["mise", "dnf"], False, cli.ask_for_sudo)

    def test_problems_and_what_is_left_are_reported(self):
        self.assertEqual(self.upgrade(problems={"dnf": "failed"}, left={"fwupd": "there are updates"}), 1)
        self.assertEqual(
            self.printed,
            "\nFinished, but with problems:\n  - dnf: failed\n\nLeft for you:\n  - fwupd: there are updates\n",
        )
        self.assertEqual(self.upgrade(left={"fwupd": "there are updates"}), 0)
        self.assertEqual(self.printed, "\nAll done.\n\nLeft for you:\n  - fwupd: there are updates\n")

    def test_refusals(self):
        # A formula that has no upgrade is not a name.
        self.assertRegex(self.upgrade("fd"), "unknown upgrade fd, choose from: dnf, flatpak, mise$")
        self.runner.assert_not_called()
        for options, reason in (({"distro": "ubuntu"}, "ubuntu"), ({"uid": 0}, "root")):
            with self.subTest(reason), mock.patch.object(cli.upgrades, "run") as run:
                self.assertIn(reason, self.main("upgrade", **options))
                run.assert_not_called()

    def test_help_shows_the_names(self):
        self.assertFalse(self.upgrade("--help"))
        shown = " ".join(self.printed.split())  # however the lines were wrapped
        self.assertIn("one of: dnf, flatpak, mise", shown)
        self.assertIn("--no-cleanup", shown)


if __name__ == "__main__":
    unittest.main()
