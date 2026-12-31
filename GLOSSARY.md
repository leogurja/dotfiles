# Dotfiles

The setup of a Fedora machine: what it should have, and the command line that installs, upgrades and removes it.

## Language

**Formula**:
One thing that can be installed and checked by name, such as a package, an app or a setting. What Homebrew calls a formula is a package here.

**Catalog**:
Every **formula** that a machine can have, in the order to install them. What a formula depends on is part of it.

**Status**:
What the machine has of a **formula**: installed, partially installed, missing, or missing dependencies when it is there but something that it runs on is not installed. Only what is installed is left out of a **queue**.

**Package list**:
The packages or apps that every machine should have and that are only installed, one kind per file, each by what its package manager calls it. It is not a menu to choose from: what a machine lacks is missing.
_Avoid_: list alone, which is also a command

**Queue**:
What an install will run, in order, decided before anything on the machine changes. Each item is a **formula** or a **batch**.
_Avoid_: plan, step

**Batch**:
**Formulae** of the same kind that a single command installs, and that succeed or fail together. Optimizing a **queue** makes them.

**Upgrade**:
Bringing to its newest version, by name, either a **formula** that has one to get or all that dnf or Flatpak installed, which reaches beyond the **catalog**. It is left out when what it upgrades is not installed.
_Avoid_: update

**Sync**:
Settling, app by app, each difference between a **package list** and the machine, by changing one or the other. A difference that is skipped is not remembered.
_Avoid_: update, dump
