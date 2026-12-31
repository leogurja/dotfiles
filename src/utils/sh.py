"""Runs commands."""

import subprocess
from pathlib import Path
from typing import IO


class CommandFailed(Exception):
    """A command did not succeed. What it printed says why."""

    def __init__(self) -> None:
        super().__init__("failed, see the output above")


def exit_code(
    *command: str,
    input: str | None = None,
    stdin: int | IO[str] = subprocess.DEVNULL,
    quiet: bool = False,
) -> int:
    """Runs a command, showing its output unless quiet, and returns its exit code, 127 if it is not there."""
    if input is not None:
        stdin = subprocess.PIPE
    try:
        process = subprocess.Popen(command, stdin=stdin, stdout=subprocess.DEVNULL if quiet else None, text=True)
    except FileNotFoundError:
        print(f"{command[0]}: command not found")
        return 127
    try:
        process.communicate(input)
    except KeyboardInterrupt:
        process.wait()  # let it clean up; dnf needs that
        raise
    return process.returncode


def run(
    *command: str,
    input: str | None = None,
    stdin: int | IO[str] = subprocess.DEVNULL,
    quiet: bool = False,
    check: bool = True,
) -> bool:
    """Runs a command, showing its output unless quiet.

    Raises CommandFailed if it fails. Without check, returns whether it succeeded.
    """
    succeeded = exit_code(*command, input=input, stdin=stdin, quiet=quiet) == 0
    if check and not succeeded:
        raise CommandFailed
    return succeeded


def ok(*command: str) -> bool:
    """Returns whether a command succeeds, without showing its output."""
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def output(*command: str) -> str:
    """Returns what a command prints, or nothing if it fails."""
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    except FileNotFoundError:
        return ""
    return result.stdout if result.returncode == 0 else ""


def write_as_root(file: Path, text: str) -> None:
    """Writes a file that only root can change."""
    run("sudo", "tee", str(file), input=text, quiet=True)  # tee repeats the text


def run_script(url: str, shell: str = "sh", **environment: object) -> None:
    """Downloads a script and runs it."""
    script = output("curl", "-fsSL", url)
    if not script:
        raise CommandFailed
    variables = [f"{name}={value}" for name, value in environment.items()]
    run("env", *variables, shell, "-c", script)
