# Dotfiles

Fish, distrobox, starship and more — managed with [chezmoi](https://www.chezmoi.io/).

## Setup

On a new Fedora machine:

```bash
curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/install.sh | bash
```

It installs the packages, [mise](https://mise.jdx.dev), pnpm, Claude Code and Codex (with [Homebrew](https://brew.sh)), Node.js (with mise), these dotfiles, the agent skills and the Flatpaks, logs in to GitHub and makes fish the login shell. It is safe to run again.

It is made of formulae, in `src/formulae/`. Each one installs and checks for one thing, and names the formulae it needs to be installed and to run. In fish, `dots` manages them (elsewhere, `./src/cli.py`):

```bash
dots list                 # what is installed, with each package list in one line; or: dots status
dots list all             # with the dependencies too
dots install fd-find gh   # with their dependencies; without names, everything
dots upgrade              # bring what is installed to its newest version; or only: dots upgrade brew mise
dots sync-flatpaks        # ask what to do with the apps that are only in the package list or only here
dots help
```

For the dotfiles only, install chezmoi and run `chezmoi init leogurja --apply`. `.chezmoiroot` points to `home`, so only `home/` is the chezmoi source.

## Day to day

```bash
chezmoi add ~/.config/some/file   # start managing a file
chezmoi edit ~/.config/fish/config.fish
chezmoi apply
chezmoi diff
```

## Packages

The package lists are in `config/`, and `src/formulae/package_lists.py` reads them. Each line is what the package manager calls a package or an app. To add a package, prefer Flatpak for desktop apps and dnf for the rest, and leave Homebrew for what dnf does not have or gets late. A package that needs an extra repository gets it in `src/formulae/dnf/package.py`.

The lists are only for what is installed and nothing more. A package or an app that does more, as `fwupd`, mise, Claude Code and Gear Lever do with their upgrades, is a formula in a file of its own and stays out of the lists. If a list names its package anyway, the formula is the one that counts.

One command installs all the dnf packages that are missing, another those of Homebrew, and another all the Flatpaks. If that command fails because of one of them, none are installed. The same happens if one of them needs something that failed, such as its repository.

Test the setup with `python3 -m unittest discover src/test` (seconds, everything faked) and `./src/test/container.py` (minutes, from scratch in podman).

## Upgrades

`dots upgrade` first upgrades all that dnf and Flatpak installed, then each formula that has an `upgrade()`, in the order of the catalog. Each one runs only when its formula is installed, and one that fails does not stop the others.

| Upgrade | What it brings to its newest version |
| --- | --- |
| `dnf` | Every package, not only those of the package list |
| `flatpak` | Everything installed for the system; then it removes the runtimes left unused |
| `fwupd` | Nothing: it shows the updates of firmware, which `fwupdmgr update` applies |
| `brew` | Homebrew and everything it installed, as mise, pnpm, Claude Code and Codex; then it removes the old versions |
| `mise` | The tools of mise, because `brew` upgrades mise; then it removes the versions left unused |
| `claude-code` | The plugins of the user, because `brew` upgrades Claude Code |
| `agent-skills` | The global skills, see below |
| `it.mijorus.gearlever` | The AppImages that Gear Lever manages |

`--no-cleanup` keeps what they leave unused. The dotfiles are not upgraded: use git and `chezmoi apply`.

The packages and apps of the lists have no upgrade of their own, because dnf, Homebrew and Flatpak upgrade them.

## Agent skills

`dots install agent-skills` installs any skill listed in `home/dot_agents/dot_skill-lock.json` that is missing from `~/.agents/skills`; `chezmoi apply` alone does not. `dots upgrade agent-skills` updates them with `npx skills update -g`. If that changes `~/.agents/.skill-lock.json`, it saves the lock with `chezmoi re-add` and commits it, for you to push. It does neither if the lock already differed from the one in the repo, which is then yours to settle. After adding skills, save the lock with `chezmoi re-add ~/.agents/.skill-lock.json`.
