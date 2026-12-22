# Dotfiles

Fish, distrobox, starship and more — managed with [chezmoi](https://www.chezmoi.io/).

## Setup

On a new Fedora or Ubuntu (26.10 or later) machine:

```bash
curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/setup/install.sh | bash
```

Ubuntu Desktop comes without curl: run `sudo apt install curl` first.

It installs the packages, Homebrew, Node.js, these dotfiles, the agent skills and the Flatpaks, logs in to GitHub and makes fish the login shell. It is safe to run again, and each script in `setup/` also runs on its own.

For the dotfiles only, install chezmoi and run `chezmoi init leogurja --apply`. `.chezmoiroot` points to `home`, so only `home/` is the chezmoi source.

## Day to day

```bash
chezmoi add ~/.config/some/file   # start managing a file
chezmoi edit ~/.config/fish/config.fish
chezmoi apply
chezmoi diff
```

## Packages

The lists are in `setup/config/`. Save the Flatpaks and fish config of this machine with `./setup/dump.sh`; the other lists are edited by hand. To add a package, prefer Flatpak for desktop apps, then dnf/apt, then Homebrew.

Test the setup scripts with `./setup/test/unit.sh` (seconds, everything faked) and `./setup/test/container.sh fedora|ubuntu` (minutes, from scratch in podman).

## Agent skills

`chezmoi apply` installs any skill listed in `~/.agents/.skill-lock.json` that is missing from `~/.agents/skills` (needs `npx`). `topgrade` updates them with `npx skills update -g`. After adding or updating skills, save the lock with `chezmoi re-add ~/.agents/.skill-lock.json`.
