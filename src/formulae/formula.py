from abc import ABC, abstractmethod


class Formula(ABC):
    """Something to install. The names are unique, and are the ones used in the command line.

    install() and uninstall() do not need to report failures: installed() is
    checked afterwards. They can raise Failed to give a better reason.
    """

    name: str
    # Needed only to install it.
    install_dependencies: "tuple[Formula, ...]" = ()
    # Needed for it to work: without them it counts as missing, and they cannot be removed before it.
    runtime_dependencies: "tuple[Formula, ...]" = ()
    # Formulae with the same batch are installed together, by install_batch(). It is shown when they fail.
    batch: "str | None" = None

    @property
    def dependencies(self):
        return (*self.runtime_dependencies, *self.install_dependencies)

    @abstractmethod
    def installed(self) -> bool: ...

    @abstractmethod
    def install(self) -> None: ...

    @abstractmethod
    def uninstall(self) -> None: ...

    @classmethod
    def install_batch(cls, formulae) -> None:
        """Installs formulae of this class. Override it, and set batch, if a single command can install them all."""
        for formula in formulae:
            formula.install()

    def __eq__(self, other):
        return type(self) is type(other) and self.name == other.name

    def __hash__(self):
        return hash((type(self), self.name))

    def removable(self) -> bool:
        """Whether there is something to uninstall. Override it if the formula can be half installed."""
        return self.installed()
