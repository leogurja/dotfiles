# Dotfiles

Fish, distrobox, starship and more — managed with [chezmoi](https://www.chezmoi.io/).

## Setup

On a new Fedora machine:

```bash
curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/install.sh | bash
```

It installs the packages, Node.js (with [mise](https://mise.jdx.dev)), pnpm, Claude Code, these dotfiles, the agent skills and the Flatpaks, logs in to GitHub and makes fish the login shell. It is safe to run again.

It is made of formulae, in `src/formulae/`. Each one installs and checks for one thing, and names the formulae it needs to be installed and to run. In fish, `dots` manages them (elsewhere, `./src/cli.py`):

```bash
dots list                 # what is installed, with each package list in one line; or: dots status
dots list all             # with the dependencies too
dots install fd-find gh   # with their dependencies; without names, everything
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

The lists are in `config/`. To add a package, prefer Flatpak for desktop apps and dnf for the rest. A package that needs an extra repository gets it in `src/formulae/dnf/package.py`.

One command installs all the dnf packages that are missing, and another all the Flatpaks. If that command fails because of one of them, none are installed. The same happens if one of them needs something that failed, such as its repository.

Test the setup with `python3 -m unittest discover src/test` (seconds, everything faked) and `./src/test/container.py` (minutes, from scratch in podman).

## Agent skills

`dots install agent-skills` installs any skill listed in `home/dot_agents/dot_skill-lock.json` that is missing from `~/.agents/skills`; `chezmoi apply` alone does not. `topgrade` updates them with `npx skills update -g`. After adding or updating skills, save the lock with `chezmoi re-add ~/.agents/.skill-lock.json`.
