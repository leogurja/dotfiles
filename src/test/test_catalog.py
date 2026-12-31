#!/usr/bin/env python3
"""Tests for the catalog, and for the queue that installs what it lacks."""

import sys
import unittest
from collections.abc import Iterable
from pathlib import Path
from typing import Self
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from formulae.catalog import Catalog  # noqa: E402
from formulae.failed import Failed  # noqa: E402
from formulae.formula import BatchFormula, Formula  # noqa: E402
from formulae.queue import Batch, Queue  # noqa: E402


class Fake(Formula):
    def __init__(
        self,
        name: str,
        *runtime: Formula,
        install: Iterable[Formula] = (),
        installed: bool = False,
        partially: bool = False,
        broken: bool = False,
    ) -> None:
        self.name = name
        self.runtime_dependencies = runtime
        self.install_dependencies = tuple(install)
        self.present = installed
        self.partially = partially
        self.broken = broken

    def installed(self):
        log.append(f"?{self.name}")
        return self.present

    def partially_installed(self):
        return self.partially

    def install(self):
        log.append(f"+{self.name}")
        if self.broken:
            raise Failed("broken")


class Package(BatchFormula, Fake):
    batch = "packages"

    @classmethod
    def install_batch(cls, formulae: list[Self]) -> None:
        log.append("+" + "+".join(formula.name for formula in formulae))
        if any(formula.broken for formula in formulae):  # together, or not at all
            raise Failed("broken")


class App(Package):
    batch = "apps"


def installs() -> list[str]:
    return [line for line in log if line.startswith("+")]


def names(queue: Queue) -> list[str | list[str]]:
    """The names of what is in the queue, with those of a batch in a list of their own."""
    return [[formula.name for formula in item.formulae] if isinstance(item, Batch) else item.name for item in queue.items]


class Quiet(unittest.TestCase):
    def setUp(self):
        global log
        log = []
        printing = mock.patch("builtins.print")
        printing.start()
        self.addCleanup(printing.stop)


class CatalogTest(Quiet):
    def test_dependencies_are_part_of_the_catalog(self):
        node = Fake("node", Fake("mise", install=[Fake("curl")]))
        self.assertEqual(Catalog([node]).names(), ["curl", "mise", "node"])

    def test_leaves_are_what_no_other_formula_depends_on(self):
        mise = Fake("mise", install=[Fake("curl")])
        self.assertEqual(Catalog([Fake("node", mise), mise, Fake("steam")]).leaves(), ["node", "steam"])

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

        class IncompleteBatch(BatchFormula, Fake):
            batch = "incomplete"

        with self.assertRaises(TypeError):
            IncompleteBatch("a")

    def test_status(self):
        catalog = Catalog([Fake("fd", installed=True), Fake("gh"), Fake("dotfiles", partially=True)])
        statuses = {name: catalog.status(name) for name in catalog.names()}
        self.assertEqual(statuses, {"fd": "installed", "gh": "missing", "dotfiles": "partially installed"})

    def test_what_lacks_something_it_runs_on_has_missing_dependencies(self):
        for mise in (Fake("mise"), Fake("mise", partially=True)):
            with self.subTest(partially=mise.partially):
                catalog = Catalog([Fake("npm", Fake("node", mise, installed=True), installed=True)])
                self.assertEqual(catalog.status("node"), "missing dependencies")
                self.assertEqual(catalog.status("npm"), "missing dependencies")  # even if indirectly

    def test_what_is_installed_does_not_need_its_install_dependencies(self):
        catalog = Catalog([Fake("mise", install=[Fake("curl")], installed=True)])
        self.assertEqual(catalog.status("mise"), "installed")

    def test_what_is_missing_is_missing_whatever_it_runs_on(self):
        self.assertEqual(Catalog([Fake("node", Fake("mise"))]).status("node"), "missing")

    def test_the_machine_is_asked_only_once(self):
        mise = Fake("mise", installed=True)
        catalog = Catalog([Fake("node", mise, installed=True), Fake("witr", mise, installed=True)])
        for name in ("node", "witr", "mise", "node"):
            catalog.status(name)
        self.assertEqual(sorted(log), ["?mise", "?node", "?witr"])


class QueueTest(Quiet):
    def install(self, catalog: Catalog, asked: list[str] | None = None) -> dict[str, str]:
        return Queue.build(catalog, asked or catalog.names()).optimize().run()

    # What is in the queue.

    def test_dependencies_come_first_and_once(self):
        mise = Fake("mise", install=[Fake("curl")])
        catalog = Catalog([Fake("node", mise), Fake("witr", mise), mise])
        self.assertEqual(names(Queue.build(catalog, ["node", "witr"])), ["curl", "mise", "node", "witr"])

    def test_the_same_dependency_can_be_created_twice(self):
        catalog = Catalog([Fake("node", Fake("mise")), Fake("witr", Fake("mise"))])
        self.assertEqual(names(Queue.build(catalog, ["node", "witr"])), ["mise", "node", "witr"])

    def test_only_what_was_asked_for(self):
        self.assertEqual(names(Queue.build(Catalog([Fake("a"), Fake("b")]), ["b"])), ["b"])

    def test_in_the_order_of_the_catalog(self):
        self.assertEqual(names(Queue.build(Catalog([Fake("a"), Fake("b")]), ["b", "a"])), ["a", "b"])

    def test_what_is_installed_is_left_out(self):
        curl = Fake("curl")
        mise = Fake("mise", install=[curl], installed=True)
        catalog = Catalog([Fake("node", mise), Fake("pnpm", install=[curl]), Package("fd", installed=True)])
        self.assertEqual(names(Queue.build(catalog, ["node", "mise", "fd"])), ["node"])
        self.assertEqual(names(Queue.build(catalog, catalog.names())), ["curl", "node", "pnpm"])

    def test_what_lacks_something_it_runs_on_is_installed_again(self):
        catalog = Catalog([Fake("npm", Fake("node", Fake("mise"), installed=True), installed=True)])
        self.assertEqual(names(Queue.build(catalog, ["npm"])), ["mise", "node", "npm"])

    def test_what_is_partially_installed_is_installed(self):
        catalog = Catalog([Fake("dotfiles", partially=True)])
        self.assertEqual(names(Queue.build(catalog, ["dotfiles"])), ["dotfiles"])

    def test_nothing_is_installed_while_building_or_optimizing(self):
        catalog = Catalog([Fake("node", Fake("mise")), Package("fd")])
        Queue.build(catalog, catalog.names()).optimize()
        self.assertEqual(installs(), [])

    # What is joined.

    def test_a_batch_is_where_the_first_of_its_formulae_was(self):
        login = Fake("login", Package("gh"))
        catalog = Catalog([Fake("config"), login, Package("fd"), Fake("node"), Package("fish")])
        queue = Queue.build(catalog, catalog.names())
        self.assertEqual(names(queue), ["config", "gh", "login", "fd", "node", "fish"])
        self.assertEqual(names(queue.optimize()), ["config", ["gh", "fd", "fish"], "login", "node"])

    def test_what_a_batch_depends_on_comes_first(self):
        catalog = Catalog([Package("fd"), Fake("node"), Package("steam", Fake("rpm-fusion"))])
        queue = Queue.build(catalog, catalog.names()).optimize()
        self.assertEqual(names(queue), ["rpm-fusion", ["fd", "steam"], "node"])

    def test_a_batch_takes_only_formulae_of_its_kind(self):
        catalog = Catalog([Package("fd"), App("zen"), Package("gh"), App("frog")])
        self.assertEqual(names(Queue.build(catalog, catalog.names()).optimize()), [["fd", "gh"], ["zen", "frog"]])

    def test_a_class_of_its_own_joins_the_batch_of_its_kind(self):
        class Fwupd(Package):  # a package that does more
            pass

        catalog = Catalog([Package("fd"), Fake("node"), Fwupd("fwupd"), App("zen")])
        self.assertEqual(names(Queue.build(catalog, catalog.names()).optimize()), [["fd", "fwupd"], "node", ["zen"]])
        self.assertEqual(self.install(catalog), {})
        self.assertEqual(installs(), ["+fd+fwupd", "+node", "+zen"])

    def test_a_batch_can_have_a_single_formula(self):
        catalog = Catalog([Fake("mise", install=[Package("curl")]), Package("fd", installed=True)])
        self.assertEqual(names(Queue.build(catalog, catalog.names()).optimize()), [["curl"], "mise"])

    def test_a_batch_depends_on_what_its_formulae_depend_on(self):
        copr = Fake("copr")
        batch = Batch([Package("tool"), Package("starship", copr), Package("plugin", Package("tool"), copr)])
        self.assertEqual(batch.dependencies, (copr,))  # once, and not on its own formulae

    def test_a_batch_cannot_be_in_the_middle_of_itself(self):
        catalog = Catalog([Package("plugin", Fake("repository", Package("tool"))), Package("fd")])
        queue = Queue.build(catalog, catalog.names())
        with self.assertRaisesRegex(ValueError, "packages cannot be one batch"):
            queue.optimize()

    def test_optimizing_changes_only_how_many_commands_install(self):
        mise = Fake("mise", install=[Package("curl")])
        catalog = Catalog([Fake("login", Package("gh")), Package("fd"), mise, App("zen", Fake("flathub")), App("frog")])
        queue = Queue.build(catalog, catalog.names())
        self.assertEqual(queue.run(), {})
        one_by_one = installs()
        self.assertEqual(one_by_one, ["+gh", "+login", "+fd", "+curl", "+mise", "+flathub", "+zen", "+frog"])
        log.clear()
        self.assertEqual(queue.optimize().run(), {})
        self.assertEqual(installs(), ["+gh+fd+curl", "+login", "+mise", "+flathub", "+zen+frog"])
        self.assertEqual(sorted("".join(installs())[1:].split("+")), sorted("".join(one_by_one)[1:].split("+")))

    # What runs.

    def test_installs_in_order(self):
        mise = Fake("mise", install=[Fake("curl")])
        self.assertEqual(self.install(Catalog([Fake("node", mise), Fake("witr", mise)])), {})
        self.assertEqual(installs(), ["+curl", "+mise", "+node", "+witr"])

    def test_nothing_is_checked_after_installing(self):
        catalog = Catalog([Fake("gh", Fake("fd"))])
        self.assertEqual(self.install(catalog), {})
        self.assertEqual(log, ["?fd", "?gh", "+fd", "+gh"])

    def test_a_failure_leaves_out_only_what_depends_on_it(self):
        mise = Fake("mise", install=[Fake("curl", broken=True)])
        problems = self.install(Catalog([Fake("node", mise), Fake("steam")]))
        self.assertEqual(installs(), ["+curl", "+steam"])
        self.assertEqual(problems, {"curl": "broken", "mise": "needs curl", "node": "needs mise"})
        self.assertEqual(list(problems), ["curl", "mise", "node"])

    def test_what_lacks_something_that_fails_is_a_problem_too(self):
        catalog = Catalog([Fake("node", Fake("mise", broken=True), installed=True)])
        self.assertEqual(self.install(catalog), {"mise": "broken", "node": "needs mise"})

    def test_what_is_installed_does_not_wait_for_what_installed_it(self):
        tool = Package("tool")
        catalog = Catalog([App("app", install=[tool], installed=True), Fake("other", install=[tool])])
        self.assertEqual(self.install(catalog, ["app", "other"]), {})
        self.assertEqual(installs(), ["+tool", "+other"])

    def test_the_reason_of_a_failure_is_kept(self):
        login = Fake("login")
        login.install = mock.Mock(side_effect=Failed("no terminal"))
        self.assertEqual(self.install(Catalog([login])), {"login": "no terminal"})

    def test_a_batch_fails_as_one(self):
        mise = Fake("mise", install=[Package("curl")])
        catalog = Catalog([Package("nope", broken=True), Package("fd"), mise, Fake("trackpad")])
        problems = self.install(catalog)
        self.assertEqual(installs(), ["+nope+fd+curl", "+trackpad"])
        self.assertEqual(problems, {"packages": "broken", "mise": "needs curl"})

    def test_a_batch_of_one_fails_by_the_name_of_its_formula(self):
        self.assertEqual(self.install(Catalog([Package("nope", broken=True)])), {"nope": "broken"})

    def test_a_batch_is_left_out_if_one_of_its_formulae_lacks_something(self):
        starship = Package("starship", Fake("copr", broken=True))
        catalog = Catalog([starship, Package("fd"), Fake("login", Package("gh")), Fake("node")])
        problems = self.install(catalog)
        self.assertEqual(installs(), ["+copr", "+node"])
        self.assertEqual(problems, {"copr": "broken", "packages": "needs copr", "login": "needs gh"})


if __name__ == "__main__":
    unittest.main()
