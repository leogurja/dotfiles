"""What an install runs, in order, decided before anything on the machine changes."""

from typing import Self

from utils import sh

from .catalog import Catalog
from .failed import Failed
from .formula import BatchFormula, Formula


class Batch:
    """Formulae of the same kind that a single command installs, and that succeed or fail together."""

    def __init__(self, formulae: list[BatchFormula]) -> None:
        self.formulae = formulae

    @property
    def name(self) -> str:
        first = self.formulae[0]
        return first.name if len(self.formulae) == 1 else first.batch

    @property
    def dependencies(self) -> tuple[Formula, ...]:
        """What any of its formulae depends on, outside of it."""
        every = (dependency for formula in self.formulae for dependency in formula.dependencies)
        return tuple(dict.fromkeys(dependency for dependency in every if dependency not in self.formulae))

    def install(self) -> None:
        type(self.formulae[0]).install_batch(self.formulae)


def formulae_of(item: Formula | Batch) -> list[Formula]:
    return list(item.formulae) if isinstance(item, Batch) else [item]


class Queue:
    def __init__(self, items: list[Formula | Batch]) -> None:
        self.items = items  # in the order to install them

    @classmethod
    def build(cls, catalog: Catalog, names: list[str]) -> Self:
        """Returns what is not installed, among the formulae with these names and what they depend on."""
        formulae: list[Formula | Batch] = []

        def add(formula: Formula) -> None:
            if formula in formulae or catalog.status(formula.name) == "installed":
                return
            for dependency in formula.dependencies:
                add(catalog[dependency.name])
            formulae.append(formula)

        for name in catalog.names():
            if name in names:
                add(catalog[name])
        return cls(formulae)

    def optimize(self) -> "Queue":
        """Returns a queue that installs the same, with one batch for all the formulae that it can join."""
        batches: dict[str, Batch] = {}  # by kind, so that a class of its own joins the others of its kind
        items: list[Formula | Batch] = []
        for item in self.items:
            if not isinstance(item, BatchFormula):
                items.append(item)
                continue
            if item.batch not in batches:
                batches[item.batch] = Batch([])
                items.append(batches[item.batch])
            batches[item.batch].formulae.append(item)

        # A batch is where the first of its formulae was, which may be before what the others depend on.
        item_of = {formula: item for item in items for formula in formulae_of(item)}
        ordered: list[Formula | Batch] = []
        waiting: list[Formula | Batch] = []  # for what they depend on

        def place(item: Formula | Batch) -> None:
            if item in ordered:
                return
            if item in waiting:
                raise ValueError(f"{item.name} cannot be one batch: part of it depends on what depends on it")
            waiting.append(item)
            for dependency in item.dependencies:
                if dependency in item_of:
                    place(item_of[dependency])
            ordered.append(waiting.pop())

        for item in items:
            place(item)
        return Queue(ordered)

    def run(self) -> dict[str, str]:
        """Installs everything in order and returns the problems, by formula or batch.

        After a failure, what depends on it is left out, and the rest is installed.
        """
        problems: dict[str, str] = {}
        failed: set[Formula] = set()
        for item in self.items:
            absent = [dependency.name for dependency in item.dependencies if dependency in failed]
            reason = f"needs {', '.join(absent)}" if absent else None
            if not reason:
                print(f"\n==> Installing {', '.join(formula.name for formula in formulae_of(item))}")
                try:
                    item.install()
                except (Failed, sh.CommandFailed) as failure:
                    reason = str(failure)
            if reason:
                failed.update(formulae_of(item))
                print(f"warning: {item.name}: {reason}")
                problems[item.name] = reason
        return problems
