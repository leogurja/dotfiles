# Dotfiles

The setup of a Fedora machine: what it should have, and the command line that installs and removes it.

## Language

**Formula**:
One thing that can be installed, checked and removed by name, such as a package, an app or a setting.

**Package list**:
The names of the packages or apps that every machine should have, one kind per file. It is not a menu to choose from: what a machine lacks is missing.
_Avoid_: list alone, which is also a command

**Batch**:
**Formulae** of the same kind that are installed by a single command, and that succeed or fail together. Removals are never batched.

**Sync**:
Settling, app by app, each difference between a **package list** and the machine, by changing one or the other. A difference that is skipped is not remembered.
_Avoid_: update, dump
