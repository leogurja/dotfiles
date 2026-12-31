import json
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..failed import Failed
from ..formula import Formula
from ..tools.mise import mise
from ..tools.mise_tool import MiseTool

# The dotfile, not the copy in the home directory: that one also has the skills that were not saved yet.
LOCK = Path(__file__).resolve().parents[3] / "home/dot_agents/dot_skill-lock.json"
SKILLS = Path.home() / ".agents/skills"
# The lock file of the skills that are on this machine, which the dotfile is a copy of.
MACHINE_LOCK = Path.home() / ".agents/.skill-lock.json"


def skills(*arguments: str) -> bool:
    # Not the npx in PATH, which only works after the dotfiles choose a default version of Node.js.
    return sh.run(*mise("exec", "node@latest", "--", "npx", "-y", "skills", *arguments))


class AgentSkills(Formula):
    """The global skills in the lock file, which is one of the dotfiles."""

    name = "agent-skills"
    install_dependencies = (MiseTool("node"), DnfPackage("git"))

    def names(self, present: bool) -> list[str]:
        """Returns the names of the skills in the lock file that are there, or of those that are not."""
        names = json.loads(LOCK.read_text())["skills"]
        return [name for name in names if (SKILLS / name / "SKILL.md").exists() == present]

    def installed(self) -> bool:
        return not self.names(present=False)

    def partially_installed(self) -> bool:
        return bool(self.names(present=True))

    def install(self) -> None:
        lock = json.loads(LOCK.read_text())
        sources = {}
        for name in self.names(present=False):
            skill = lock["skills"][name]
            version = skill.get("commit") or skill.get("ref")
            source = f"{skill['sourceUrl']}#{version}" if version else skill["sourceUrl"]
            sources.setdefault(source, []).append(name)
        for source, names in sources.items():
            # A bare install reads only the lock file of a project, never the global one, so name each source.
            # Without --no-lockfile it would change the lock file, which is one of the dotfiles.
            options = ["-g", "-y", "-q", "--no-lockfile", "--agent", *lock["lastSelectedAgents"]]
            skills("install", source, *options, "--skill", *names)

    def machine_lock(self) -> str:
        return MACHINE_LOCK.read_text() if MACHINE_LOCK.exists() else ""

    def upgrade(self, cleanup: bool) -> str | None:
        """A lock file that changes is saved to the dotfiles and committed."""
        lock = str(MACHINE_LOCK)
        # Otherwise saving it would also save what the machine and the repo did not agree on.
        was_saved = sh.ok("chezmoi", "verify", lock)
        before = self.machine_lock()
        skills("update", "-g", "-y")
        if self.machine_lock() == before:
            return None
        if not was_saved:
            raise Failed(f"upgraded, but the lock file already differed from the dotfile, see: chezmoi diff {lock}")
        sh.run("chezmoi", "re-add", lock)
        dotfile = sh.output("chezmoi", "source-path", lock).strip()
        if not dotfile:
            raise Failed("upgraded, but the dotfile of the lock file was not found to commit it")
        # Only the lock file, whatever else has changed in the repo.
        sh.run("chezmoi", "git", "--", "commit", "-m", "Update the agent skills", "--", dotfile)
        return "the lock file was committed, push it with: chezmoi git push"
