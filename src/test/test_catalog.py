#!/usr/bin/env python3
"""Tests for how formulae are ordered, installed and uninstalled."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from formulae.catalog import Catalog  # noqa: E402
from formulae.failed import Failed  # noqa: E402
from formulae.formula import Formula  # noqa: E402


class Fake(Formula):
    def __init__(self, name, *runtime, install=(), installed=False, broken=False):
        self.name = name
        self.runtime_dependencies = runtime
        self.install_dependencies = tuple(install)
        self.present = installed
        self.broken = broken

    def installed(self):
        return self.present

    def install(self):
        log.append(f"+{self.name}")
        self.present = not self.broken

    def uninstall(self):
        log.append(f"-{self.name}")
        self.present = self.broken


class Package(Fake):
    batch = "packages"

    @classmethod
    def install_batch(cls, formulae):
        log.append("+" + "+".join(formula.name for formula in formulae))
        for formula in formulae:  # together, or not at all
            formula.present = not any(other.broken for other in formulae)


class CatalogTest(unittest.TestCase):
    def setUp(self):
        global log
        log = []
        printing = mock.patch("builtins.print")
        printing.start()
        self.addCleanup(printing.stop)

    def test_dependencies_come_first_and_once(self):
        mise = Fake("mise", install=[Fake("curl")])
        catalog = Catalog([Fake("node", mise), Fake("witr", mise), mise])
        self.assertEqual(catalog.install(["node", "witr"]), {})
        self.assertEqual(log, ["+curl", "+mise", "+node", "+witr"])

    def test_dependencies_are_part_of_the_catalog(self):
        node = Fake("node", Fake("mise", install=[Fake("curl")]))
        self.assertEqual(Catalog([node]).names(), ["curl", "mise", "node"])

    def test_leaves_are_what_no_other_formula_depends_on(self):
        mise = Fake("mise", install=[Fake("curl")])
        self.assertEqual(Catalog([Fake("node", mise), mise, Fake("steam")]).leaves(), ["node", "steam"])

    def test_the_same_dependency_can_be_created_twice(self):
        catalog = Catalog([Fake("node", Fake("mise")), Fake("witr", Fake("mise"))])
        catalog.install(["node", "witr"])
        self.assertEqual(log, ["+mise", "+node", "+witr"])

    def test_installs_only_what_was_asked_for(self):
        Catalog([Fake("a"), Fake("b")]).install(["b"])
        self.assertEqual(log, ["+b"])

    def test_installed_formulae_are_skipped(self):
        Catalog([Fake("node", Fake("mise", installed=True))]).install(["node"])
        self.assertEqual(log, ["+node"])

    def test_a_failure_stops_only_what_depends_on_it(self):
        mise = Fake("mise", install=[Fake("curl", broken=True)])
        problems = Catalog([Fake("node", mise), Fake("steam")]).install(["node", "steam"])
        self.assertEqual(log, ["+curl", "+steam"])
        self.assertEqual(problems, {"curl": mock.ANY, "mise": "needs curl", "node": "needs mise"})
        self.assertEqual(list(problems), ["curl", "mise", "node"])

    def test_what_is_installed_does_not_need_its_install_dependencies(self):
        curl = Fake("curl", broken=True)
        catalog = Catalog([Fake("mise", install=[curl], installed=True), Fake("pnpm", install=[curl])])
        self.assertEqual(catalog.install(["mise"]), {})
        self.assertEqual(log, [])  # not even installed
        self.assertEqual(catalog.install(["mise", "pnpm"]), {"curl": mock.ANY, "pnpm": "needs curl"})

    def test_what_is_installed_still_needs_its_runtime_dependencies(self):
        catalog = Catalog([Fake("node", Fake("mise"), installed=True)])
        self.assertEqual(catalog.install(["node"]), {})
        self.assertEqual(log, ["+mise"])
        catalog = Catalog([Fake("node", Fake("mise", broken=True), installed=True)])
        self.assertEqual(catalog.install(["node"]), {"mise": mock.ANY, "node": "needs mise"})

    def test_the_reason_of_a_failure_is_kept(self):
        login = Fake("login")
        login.install = mock.Mock(side_effect=Failed("no terminal"))
        self.assertEqual(Catalog([login]).install(["login"]), {"login": "no terminal"})

    def test_a_batch_is_installed_at_once_where_its_first_formula_would_be(self):
        login = Fake("login", Package("gh"))
        catalog = Catalog([Fake("config"), login, Package("fd"), Fake("node"), Package("fish")])
        self.assertEqual(catalog.install(catalog.names()), {})
        self.assertEqual(log, ["+config", "+gh+fd+fish", "+login", "+node"])

    def test_what_a_batch_depends_on_comes_first(self):
        catalog = Catalog([Package("fd"), Fake("node"), Package("steam", Fake("rpm-fusion"))])
        catalog.install(catalog.names())
        self.assertEqual(log, ["+rpm-fusion", "+fd+steam", "+node"])

    def test_a_batch_has_only_what_is_needed_and_missing(self):
        mise = Fake("mise", install=[Package("curl")])
        catalog = Catalog([Package("fd"), Package("make", installed=True), Package("gh"), mise])
        catalog.install(["fd", "make", "mise"])
        self.assertEqual(log, ["+fd+curl", "+mise"])

    def test_a_batch_that_fails_stops_only_what_depends_on_it(self):
        mise = Fake("mise", install=[Package("curl")])
        catalog = Catalog([Package("nope", broken=True), Package("fd"), mise, Fake("trackpad")])
        problems = catalog.install(catalog.names())
        self.assertEqual(log, ["+nope+fd+curl", "+trackpad"])
        self.assertEqual(list(problems), ["packages", "mise"])  # one line for the batch
        for name in ("nope", "fd", "curl"):
            self.assertIn(name, problems["packages"])
        self.assertEqual(problems["mise"], "needs curl")

    def test_a_batch_leaves_out_what_misses_a_dependency(self):
        starship = Package("starship", Fake("copr", broken=True))
        catalog = Catalog([starship, Package("fd"), Package("fish")])
        problems = catalog.install(catalog.names())
        self.assertEqual(log, ["+copr", "+fd+fish"])
        self.assertEqual(problems, {"copr": mock.ANY, "starship": "needs copr"})

    def test_a_batch_that_misses_the_same_dependency_is_one_problem(self):
        flathub = Fake("flathub", broken=True)
        catalog = Catalog([Package("frog", flathub), Package("zen", flathub), Package("fd")])
        problems = catalog.install(catalog.names())
        self.assertEqual(log, ["+flathub", "+fd"])
        self.assertEqual(problems, {"flathub": mock.ANY, "packages": "needs flathub (frog, zen)"})

    def test_a_batch_can_have_two_problems(self):
        copr = Fake("copr", broken=True)
        catalog = Catalog([Package("a", copr), Package("b", copr), Package("c", broken=True), Package("d")])
        problems = catalog.install(catalog.names())
        for text in ("needs copr (a, b)", "(c, d)"):
            self.assertIn(text, problems["packages"])

    def test_a_formula_does_not_share_a_batch_with_what_it_depends_on(self):
        catalog = Catalog([Package("plugin", Fake("repository", Package("tool"))), Package("fd")])
        self.assertEqual(catalog.install(catalog.names()), {})
        self.assertEqual(log, ["+tool+fd", "+repository", "+plugin"])

    def test_uninstall_does_not_use_batches(self):
        catalog = Catalog([Package("fd", installed=True), Package("gh", installed=True)])
        self.assertEqual(catalog.uninstall(["fd", "gh"]), {})
        self.assertEqual(log, ["-gh", "-fd"])

    def test_uninstall(self):
        catalog = Catalog([Fake("node", Fake("mise", installed=True), installed=True)])
        self.assertEqual(catalog.uninstall(["node"]), {})
        self.assertEqual(log, ["-node"])

    def test_uninstall_skips_what_is_not_installed(self):
        self.assertEqual(Catalog([Fake("fd")]).uninstall(["fd"]), {})
        self.assertEqual(log, [])

    def test_uninstall_refuses_while_something_installed_runs_on_it(self):
        mise = Fake("mise", installed=True)
        catalog = Catalog([mise, Fake("node", mise, installed=True), Fake("witr", mise)])
        self.assertEqual(catalog.uninstall(["mise"]), {"mise": "needed by node"})
        self.assertEqual(log, [])

    def test_uninstall_does_not_keep_install_dependencies(self):
        curl = Fake("curl", installed=True)
        catalog = Catalog([Fake("mise", install=[curl], installed=True)])
        self.assertEqual(catalog.uninstall(["curl"]), {})
        self.assertEqual(log, ["-curl"])

    def test_uninstall_removes_dependents_first(self):
        catalog = Catalog([Fake("node", Fake("mise", installed=True), installed=True)])
        self.assertEqual(catalog.uninstall(["mise", "node"]), {})
        self.assertEqual(log, ["-node", "-mise"])

    def test_uninstall_handles_what_is_half_installed(self):
        half = Fake("dotfiles", Fake("git", installed=True))
        half.removable = lambda: "-dotfiles" not in log
        catalog = Catalog([half])
        self.assertEqual(catalog.uninstall(["git"]), {"git": "needed by dotfiles"})
        self.assertEqual(catalog.uninstall(["git", "dotfiles"]), {})
        self.assertEqual(log, ["-dotfiles", "-git"])

    def test_uninstall_reports_failures(self):
        catalog = Catalog([Fake("fd", installed=True, broken=True)])
        self.assertEqual(list(catalog.uninstall(["fd"])), ["fd"])

    def test_different_formulae_cannot_share_a_name(self):
        class Other(Fake):
            pass

        with self.assertRaises(ValueError):
            Catalog([Fake("a"), Other("a")])

    def test_every_formula_must_have_every_method(self):
        class Incomplete(Formula):
            name = "incomplete"

            def install(self):
                pass

        with self.assertRaises(TypeError):
            Incomplete()


if __name__ == "__main__":
    unittest.main()
