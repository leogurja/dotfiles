from collections.abc import Iterable

from .formula import Formula


class Catalog:
    def __init__(self, formulae: Iterable[Formula]) -> None:
        """The formulae are installed in this order, except that dependencies come first."""
        self.formulae: dict[str, Formula] = {}
        self._statuses: dict[str, str] = {}
        for formula in formulae:
            self._add(formula)

    def _add(self, formula: Formula) -> None:
        known = self.formulae.get(formula.name)
        if known is None:
            for dependency in formula.dependencies:
                self._add(dependency)
            self.formulae[formula.name] = formula
        elif known != formula:
            raise ValueError(f"two different formulae are named {formula.name}")

    def __getitem__(self, name: str) -> Formula:
        return self.formulae[name]

    def names(self) -> list[str]:
        return list(self.formulae)

    def leaves(self) -> list[str]:
        """Returns the names of the formulae that no other formula depends on."""
        needed = {dependency for formula in self.formulae.values() for dependency in formula.dependencies}
        return [name for name, formula in self.formulae.items() if formula not in needed]

    def status(self, name: str) -> str:
        """Returns installed, partially installed, missing or missing dependencies.

        It has missing dependencies when it is there, but something that it runs
        on is not installed. The machine is asked once: for a fresh answer, make
        another catalog.
        """
        if name not in self._statuses:
            formula = self.formulae[name]
            if not formula.installed():
                status = "partially installed" if formula.partially_installed() else "missing"
            elif all(self.status(dependency.name) == "installed" for dependency in formula.runtime_dependencies):
                status = "installed"
            else:
                status = "missing dependencies"
            self._statuses[name] = status
        return self._statuses[name]
