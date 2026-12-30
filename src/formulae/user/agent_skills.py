import json
from pathlib import Path

from utils import sh

from ..dnf.package import DnfPackage
from ..formula import Formula
from ..tools.mise_tool import MiseTool, mise

# The dotfile, not the copy in the home directory: that one also has the skills that were not saved yet.
LOCK = Path(__file__).resolve().parents[3] / "home/dot_agents/dot_skill-lock.json"
SKILLS = Path.home() / ".agents/skills"


def skills(*arguments):
    # Not the npx in PATH, which only works after the dotfiles choose a default version of Node.js.
    return sh.run(*mise("exec", "node@latest", "--", "npx", "-y", "skills", *arguments))


class AgentSkills(Formula):
    """The global skills in the lock file, which is one of the dotfiles."""

    name = "agent-skills"
    install_dependencies = (MiseTool("node"), DnfPackage("git"))

    def names(self, present):
        """Returns the names of the skills in the lock file that are there, or of those that are not."""
        names = json.loads(LOCK.read_text())["skills"]
        return [name for name in names if (SKILLS / name / "SKILL.md").exists() == present]

    def installed(self):
        return not self.names(present=False)

    def removable(self):
        return bool(self.names(present=True))

    def install(self):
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

    def uninstall(self):
        """Also takes them out of the lock file in the home directory, so the dotfiles count as changed."""
        skills("remove", *self.names(present=True), "-g", "-y", "-q")
