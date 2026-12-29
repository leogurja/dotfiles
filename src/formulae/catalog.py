from .failed import Failed


class Catalog:
    def __init__(self, formulae):
        """The formulae are installed in this order, except that dependencies come first."""
        self.formulae = {}
        for formula in formulae:
            self._add(formula)

    def _add(self, formula):
        known = self.formulae.get(formula.name)
        if known is None:
            for dependency in formula.dependencies:
                self._add(dependency)
            self.formulae[formula.name] = formula
        elif known != formula:
            raise ValueError(f"two different formulae are named {formula.name}")

    def __getitem__(self, name):
        return self.formulae[name]

    def names(self):
        return list(self.formulae)

    def leaves(self):
        """Returns the names of the formulae that no other formula depends on."""
        needed = {dependency for formula in self.formulae.values() for dependency in formula.dependencies}
        return [name for name, formula in self.formulae.items() if formula not in needed]

    def install(self, names):
        """Installs what is missing, after what it depends on, and returns the problems, by formula."""
        problems = {}
        seen = set()

        def visit(formula):
            if formula in seen:
                return
            seen.add(formula)
            for dependency in formula.runtime_dependencies:
                visit(self[dependency.name])
            installed = formula.installed()
            if not installed:
                for dependency in formula.install_dependencies:
                    visit(self[dependency.name])
            needed = formula.runtime_dependencies if installed else formula.dependencies
            failed = [dependency.name for dependency in needed if dependency.name in problems]
            if failed:
                problems[formula.name] = f"needs {', '.join(failed)}"
            elif not installed:
                print(f"\n==> Installing {formula.name}")
                self._change(formula, formula.install, formula.installed, problems)

        for formula in self.formulae.values():
            if formula.name in names:
                visit(formula)
        return problems

    def uninstall(self, names):
        """Uninstalls only these formulae, dependents first, and returns the problems, by formula."""
        problems = {}
        for formula in reversed(self.formulae.values()):
            if formula.name not in names or not formula.removable():
                continue
            dependents = [
                other.name
                for other in self.formulae.values()
                if formula in other.runtime_dependencies and other.removable()
            ]
            if dependents:
                problems[formula.name] = f"needed by {', '.join(dependents)}"
            else:
                print(f"\n==> Removing {formula.name}")
                self._change(formula, formula.uninstall, lambda: not formula.removable(), problems)
        return problems

    def _change(self, formula, method, succeeded, problems):
        try:
            method()
            if not succeeded():
                raise Failed("failed, see the output above")
        except Failed as reason:
            print(f"warning: {formula.name}: {reason}")
            problems[formula.name] = str(reason)
