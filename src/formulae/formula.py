from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Self


class Formula(ABC):
    """Something to install. The names are unique, and are the ones used in the command line.

    install() fails by raising, and nothing is checked afterwards. A command
    that fails already raises, see utils.sh. Raise Failed to give a better reason.

    A formula that has a newer version to get also has upgrade(cleanup), which
    fails in the same way. It returns what is left for the user to do, if
    anything, and with cleanup also removes what it leaves unused. See upgrades.
    """

    name: str
    upgrade: "Callable[[bool], str | None] | None" = None
    # Needed only to install it.
    install_dependencies: "tuple[Formula, ...]" = ()
    # Needed for it to work: without them it is installed again, after them.
    runtime_dependencies: "tuple[Formula, ...]" = ()

    @property
    def dependencies(self) -> "tuple[Formula, ...]":
        return (*self.runtime_dependencies, *self.install_dependencies)

    @abstractmethod
    def installed(self) -> bool:
        """Whether its own part is there, whatever happened to what it runs on. See Catalog.status."""

    def partially_installed(self) -> bool:
        """Whether some of it is there, when it is not installed. Override it if that can happen."""
        return False

    @abstractmethod
    def install(self) -> None: ...

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and self.name == other.name

    def __hash__(self) -> int:
        return hash((type(self), self.name))


class BatchFormula(Formula):
    """A formula that a single command can install together with others of its kind, see Batch."""

    batch: str  # the kind: what to call many of them, which are installed together

    def install(self) -> None:
        type(self).install_batch([self])

    @classmethod
    @abstractmethod
    def install_batch(cls, formulae: list[Self]) -> None: ...
