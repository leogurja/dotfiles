from .failed import Failed

SEE_OUTPUT = "failed, see the output above"


class Catalog:
    def __init__(self, formulae):
        """The formulae are installed in this order, except that dependencies come first.

        A batch is installed where the first of its formulae would be.
        """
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
        """Installs what is missing, after what it depends on, and returns the problems, by formula or batch."""
        problems = {}
        failed = set()
        pending = self._needed(names)

        def install(formula):
            if formula not in pending:
                return
            group = [formula]
            if formula.batch:
                group = [other for other in pending if other.batch == formula.batch and not waits_for_batch(other)]
            for member in group:
                for dependency in member.dependencies:
                    install(self[dependency.name])
            missing = []
            lacking = {}  # the formulae that cannot be installed, by the reason
            for member in group:
                pending.remove(member)
                installed = member.installed()
                needed = member.runtime_dependencies if installed else member.dependencies
                absent = [dependency.name for dependency in needed if dependency in failed]
                if absent:
                    lacking.setdefault(f"needs {', '.join(absent)}", []).append(member)
                elif not installed:
                    missing.append(member)
            for reason, members in lacking.items():
                failed.update(members)
                self._report(members, reason, problems)
            if missing:
                failed.update(self._install_group(missing, problems))

        def waits_for_batch(formula):
            """Returns whether it depends, even indirectly, on something that a batch will install."""
            return any(
                dependency in pending and (dependency.batch or waits_for_batch(dependency))
                for dependency in formula.dependencies
            )

        while pending:
            install(pending[0])
        return problems

    def _needed(self, names):
        """Returns these formulae and what they need, dependencies first."""
        needed = {}  # used as an ordered set

        def visit(formula):
            if formula in needed:
                return
            for dependency in formula.runtime_dependencies if formula.installed() else formula.dependencies:
                visit(self[dependency.name])
            needed[formula] = True

        for formula in self.formulae.values():
            if formula.name in names:
                visit(formula)
        return list(needed)

    def _install_group(self, formulae, problems):
        """Installs a single formula or some from the same batch, and returns those that failed."""
        print(f"\n==> Installing {', '.join(formula.name for formula in formulae)}")
        try:
            type(formulae[0]).install_batch(formulae)
            failed = [formula for formula in formulae if not formula.installed()]
            reason = SEE_OUTPUT
        except Failed as failure:
            failed = formulae
            reason = str(failure)
        if failed:
            self._report(failed, reason, problems)
        return failed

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
                try:
                    formula.uninstall()
                    if formula.removable():
                        raise Failed(SEE_OUTPUT)
                except Failed as reason:
                    self._report([formula], str(reason), problems)
        return problems

    def _report(self, formulae, reason, problems):
        """Adds one problem for a single formula, or for some from the same batch."""
        name = formulae[0].name
        if len(formulae) > 1:
            name = formulae[0].batch
            reason = f"{reason} ({', '.join(formula.name for formula in formulae)})"
        print(f"warning: {name}: {reason}")
        problems[name] = f"{problems[name]}; {reason}" if name in problems else reason
