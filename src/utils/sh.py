"""Runs commands."""

import subprocess


def run(*command, input=None, stdin=subprocess.DEVNULL, quiet=False):
    """Runs a command, showing its output unless quiet, and returns whether it succeeded."""
    if input is not None:
        stdin = subprocess.PIPE
    try:
        process = subprocess.Popen(command, stdin=stdin, stdout=subprocess.DEVNULL if quiet else None, text=True)
    except FileNotFoundError:
        print(f"{command[0]}: command not found")
        return False
    try:
        process.communicate(input)
    except KeyboardInterrupt:
        process.wait()  # let it clean up; dnf needs that
        raise
    return process.returncode == 0


def ok(*command):
    """Returns whether a command succeeds, without showing its output."""
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def output(*command):
    """Returns what a command prints, or nothing if it fails."""
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    except FileNotFoundError:
        return ""
    return result.stdout if result.returncode == 0 else ""


def write_as_root(file, text):
    """Writes a file that only root can change, and returns whether it succeeded."""
    return run("sudo", "tee", str(file), input=text, quiet=True)  # tee repeats the text


def run_script(url, **environment):
    """Downloads a script and runs it, and returns whether it succeeded."""
    script = output("curl", "-fsSL", url)
    variables = [f"{name}={value}" for name, value in environment.items()]
    return bool(script) and run("env", *variables, "sh", "-c", script)
