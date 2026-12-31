#!/usr/bin/env python3
"""Tests for how the setup behaves as a real process."""

import os
import pty
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
INSTALL = SRC.parent / "install.sh"
BASH = shutil.which("bash")
MISSING = "file:///missing.tar.gz"
# The start of a script that runs the command line on a machine of its own, where nothing is installed.
FAKE = f"""
import sys; sys.path.insert(0, {str(SRC)!r}); sys.dont_write_bytecode = True
import cli
from formulae.catalog import Catalog
from formulae.formula import Formula
from utils import sh
class Fake(Formula):
    def __init__(self, name: str): self.name = name
    def installed(self): return False
    def install(self): pass
cli.ask_for_sudo = lambda: None
cli.distro = lambda: "fedora"
cli.os.getuid = lambda: 1000
cli.package_lists.CONFIG = cli.Path('/missing')
"""
sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC))

from utils import sh  # noqa: E402


class Processes(unittest.TestCase):
    def test_run_reports_failures(self):
        self.assertTrue(sh.run("true"))
        for command in ("false", "no-such-command"):
            self.assertFalse(sh.run(command, check=False))
            with self.assertRaisesRegex(sh.CommandFailed, "see the output above"):
                sh.run(command)
        self.assertEqual(sh.output("echo", "hi"), "hi\n")
        self.assertEqual(sh.output("sh", "-c", "echo hi; exit 1"), "")
        self.assertEqual(sh.output("no-such-command"), "")
        self.assertTrue(sh.ok("true"))
        self.assertFalse(sh.ok("false"))
        self.assertFalse(sh.ok("no-such-command"))

    def test_failed_download_of_a_script(self):
        with self.assertRaises(sh.CommandFailed):
            sh.run_script("file:///missing.sh")
        sh.run_script(Path(self.script("test $A = 1")).as_uri(), A=1)
        with self.assertRaises(sh.CommandFailed):
            sh.run_script(Path(self.script("test $A = 2")).as_uri(), A=1)

    def script(self, body: str) -> str:
        file = tempfile.NamedTemporaryFile("w")
        self.addCleanup(file.close)
        file.write(body)
        file.flush()
        return file.name

    def test_the_command_line_can_be_executed(self):
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        result = subprocess.run([SRC / "cli.py", "help"], capture_output=True, text=True, env=environment)
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: dots ", result.stdout)

    def test_quiet_commands_show_nothing(self):
        code = f"{FAKE}sh.run('echo', 'LOUD'); sh.run('echo', 'QUIET', quiet=True)"
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual((result.stdout, result.stderr), ("LOUD\n", ""))

    def test_list_can_be_cut_short(self):
        code = f"{FAKE}cli.make_catalog = lambda: Catalog(map(Fake, map(str, range(5000))))\ncli.main(['list'])"
        command = f"{sys.executable} {self.script(code)} | head -n 1"
        result = subprocess.run(["bash", "-c", command], capture_output=True)
        self.assertEqual(result.stdout.count(b"\n"), 1)
        self.assertEqual(result.stderr, b"")

    def install(
        self, *command: str | Path, source: bytes = b"", **environment: str
    ) -> subprocess.CompletedProcess[bytes]:
        """Runs install.sh where only the commands it needs can be found, so not sudo."""
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            for name in ("bin", "tmp"):
                (home / name).mkdir()
            for name in ("curl", "dirname", "gzip", "mktemp", "python3", "rm", "tar"):
                (home / "bin" / name).symlink_to(shutil.which(name))
            environment = {"PATH": str(home / "bin"), "HOME": str(home), "TMPDIR": str(home / "tmp"), **environment}
            result = subprocess.run(command, input=source, env=environment, cwd=home, capture_output=True)
            self.assertEqual(list((home / "tmp").iterdir()), [], "left files behind")
            return result

    def pipe(self, source: bytes, *arguments: str, **environment: str) -> subprocess.CompletedProcess[bytes]:
        """Runs the source as `curl ... | bash` does."""
        return self.install(BASH, "-s", "--", *arguments, source=source, **environment)

    def clone(self, directory: Path) -> Path | str:
        """Puts install.sh in the directory, next to a command line that only shows its arguments."""
        (directory / "src").mkdir(parents=True)
        (directory / "src/cli.py").write_text("import sys\nprint('CLI', *sys.argv[1:])\nsys.exit(3)\n")
        return shutil.copy(INSTALL, directory)

    def test_install_uses_the_clone(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.install(BASH, self.clone(Path(directory)), "fd", "gh", DOTFILES_ARCHIVE=MISSING)
            self.assertEqual((result.stdout, result.stderr), (b"CLI install fd gh\n", b""))
            self.assertEqual(result.returncode, 3)

    def test_install_alone_downloads_the_rest(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            self.clone(directory / "repo")
            archive = directory / "dotfiles.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(directory / "repo", "dotfiles-master")
            (directory / "alone").mkdir()
            alone = shutil.copy(INSTALL, directory / "alone")
            for result in (
                self.pipe(INSTALL.read_bytes(), "fd", DOTFILES_ARCHIVE=archive.as_uri()),
                self.install(BASH, alone, "fd", DOTFILES_ARCHIVE=archive.as_uri()),
            ):
                self.assertEqual((result.stdout, result.stderr), (b"CLI install fd\n", b""))
                self.assertEqual(result.returncode, 3)

    def test_piped_without_network(self):
        result = self.pipe(INSTALL.read_bytes(), DOTFILES_ARCHIVE=MISSING)
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stderr, rb"(?m)^error: could not download")

    def test_truncated_download_runs_nothing(self):
        source = INSTALL.read_bytes()
        for size in range(0, source.rindex(b"main"), 20):
            with self.subTest(size=size):
                result = self.pipe(source[:size], DOTFILES_ARCHIVE=MISSING)
                self.assertEqual(result.stdout, b"")
                self.assertNotRegex(result.stderr, rb"(?m)^(error|curl): ")

    def test_ctrl_c_stops_even_if_the_command_exits_normally(self):
        # Like dnf, the command handles Ctrl-C and exits with an ordinary failure.
        code = f"""{FAKE}
class Dnf(Fake):
    def install(self): sh.run("bash", "-c", 'trap "sleep 0.5; echo CLEANED; exit 1" INT; echo READY; sleep 2')
class Next(Fake):
    def install(self): print("NEXT FORMULA")
cli.make_catalog = lambda: Catalog([Dnf("dnf"), Next("next")])
sys.exit(cli.main(["install"]))
"""
        pid, terminal = pty.fork()
        if pid == 0:
            os.execv(sys.executable, [sys.executable, "-c", code])
        printed = b""
        try:
            while chunk := os.read(terminal, 4096):
                if b"READY" not in printed and b"READY" in printed + chunk:
                    os.write(terminal, b"\x03")
                printed += chunk
        except OSError:  # the process closed the terminal
            pass
        status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        self.assertEqual(status, 130, printed)
        self.assertIn(b"CLEANED", printed)
        self.assertNotIn(b"NEXT FORMULA", printed)
        self.assertNotIn(b"Traceback", printed)


if __name__ == "__main__":
    unittest.main()
