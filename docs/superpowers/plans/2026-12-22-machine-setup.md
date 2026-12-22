# Setup de máquina nova Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um `curl … | bash` que leva um Fedora ou Ubuntu recém-instalado ao ambiente completo.

**Architecture:** `setup/install.sh` é autossuficiente até clonar o repo; depois chama, como processos
separados, os scripts de `setup/`, cada um lendo sua lista em `setup/config/`. Ele junta as falhas e
mostra um resumo no fim.

**Tech Stack:** Bash, shellcheck, podman para o teste de ponta a ponta. Sem dependências novas.

**Spec:** `docs/superpowers/specs/2026-12-22-machine-setup-design.md`

## Global Constraints

- Só `ID=fedora` e `ID=ubuntu`; qualquer outro para no começo com aviso. Recusa root.
- Preferência: Flatpak, AppImage, dnf/apt, Homebrew. Exceção: Steam pelo pacote da distro.
- Scripts em inglês, `#!/bin/bash`, executáveis, sem avisos no `shellcheck`.
- Contrato dos scripts de `setup/`: rodam de qualquer diretório; saem com 0 se tudo deu certo e 1 se
  algum item falhou; um item que falha escreve `warning: <item>: <motivo>` no stderr e não impede os outros.
- Listas: um item por linha. Linha vazia é ignorada, e a última linha vale mesmo sem `\n` no fim.
- Cada script acha a pasta por `config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config"`.
- Nenhum teste toca a home, os pacotes ou o Gear Lever reais.
- Commits locais; push só quando o Leonardo pedir.

## Review Focus

1. Primeira execução interrompida depois do clone: a segunda ainda precisa sobrescrever o `.bashrc` da distro (Task 5).
2. Download do `install.sh` cortado no meio: nada pode executar (Task 5).
3. Senha do sudo errada ou cancelada: para antes de instalar qualquer coisa (Task 5).
4. Homebrew instalado, mas fora do PATH (bash recém-aberto): usa o existente, não reinstala (Task 5).
5. Lista sem `\n` final ou com linha vazia: nenhum item perdido nem comando com nome vazio (Task 2).

---

### Task 1: Mover para `setup/` e revisar as listas

**Files:**
- Move: `packages/{brew,fedora-install,fedora-remove,flatpak-install}.txt` → `setup/config/`
- Move: `scripts/setup/{brew,fedora,flatpak}.sh` → `setup/`; `scripts/dump.sh` → `setup/dump.sh`; `scripts/dump/` → `setup/dump/`
- Create: `setup/config/ubuntu-install.txt`, `setup/config/appimage.txt`, `setup/test/unit.sh`
- Modify: `setup/dump.sh`, `setup/dump/flatpaks.sh`

**Interfaces:**
- Produces: as seis listas em `setup/config/`; e, em `setup/test/unit.sh`:
  - `stub <comando> [corpo]`: cria o comando falso em `$BIN` (primeiro no PATH). Cada chamada grava `<comando> <args>` em `$LOG` e depois executa o corpo.
  - `check <descrição> <comando...>`: conta e imprime `ok`/`FAIL`. O arquivo sai com 1 se houve `FAIL`.
  - Cada teste é uma função `test_*`, rodada num subshell com `HOME`, `BIN`, `LOG` e uma cópia de `setup/` (em `$SETUP`) novos. `unit.sh <filtro>` roda só os nomes que contêm o filtro.
  - O `sudo` falso padrão grava a chamada e executa os argumentos, exceto `tee`, que grava o stdin em `$LOG`.

- [ ] **Step 1: Mover com `git mv` e escrever as listas**

`brew.txt`: `asdf chezmoi topgrade witr`
`ubuntu-install.txt`: `cloc fd-find fish gh ripgrep starship steam-devices steam-installer witr`
`fedora-install.txt`: `chezmoi cloc curl distrobox fd-find fish gamescope gcc-c++ gh git make podman-compose python3-devel ripgrep starship steam steam-devices topgrade`
(um item por linha). `fedora-remove.txt` e `flatpak-install.txt` não mudam.

`appimage.txt`, com repo, arquivo da release e padrão do nome instalado pelo Gear Lever. O padrão
existe porque o T3 Code passou de "(Alpha)" para "(Beta)" e isso muda o nome do arquivo:

```
stablyai/orca orca-linux.AppImage orca
pingdotgg/t3code T3-Code-x86_64.AppImage t3_code*
```

- [ ] **Step 2: Escrever o harness e o teste do dump**

```bash
test_dump_flatpaks() {
  stub flatpak 'printf "b.app\na.app\n"'
  bash "$SETUP/dump/flatpaks.sh"
  check "writes the list" diff <(printf 'b.app\na.app\n') "$SETUP/config/flatpak-install.txt"
  stub flatpak 'exit 1'
  bash "$SETUP/dump/flatpaks.sh"
  check "keeps the list when flatpak fails" grep -qx a.app "$SETUP/config/flatpak-install.txt"
}
```

- [ ] **Step 3: Rodar e ver falhar**

Run: `bash setup/test/unit.sh dump`
Expected: FAIL nos dois (o script ainda grava em `packages/`)

- [ ] **Step 4: Ajustar `dump.sh` e `dump/flatpaks.sh`**

Caminhos relativos ao próprio script, não ao diretório atual. `flatpaks.sh` só substitui a lista
depois que `flatpak list --app --columns=application` termina bem. O `chezmoi add` dos overrides continua.

- [ ] **Step 5: Rodar e ver passar**

Run: `bash setup/test/unit.sh dump && shellcheck setup/dump.sh setup/dump/*.sh setup/test/unit.sh`
Expected: tudo `ok`, shellcheck sem saída

- [ ] **Step 6: Commit** — `git commit -m "Move machine setup into setup/"`

### Task 2: `brew.sh`, `node.sh` e `flatpak.sh`

**Files:**
- Modify: `setup/brew.sh`, `setup/flatpak.sh`
- Create: `setup/node.sh`
- Test: `setup/test/unit.sh`

**Interfaces:**
- Consumes: `brew.txt`, `flatpak-install.txt`; `stub`, `check`
- Produces: `setup/brew.sh`, `setup/node.sh`, `setup/flatpak.sh`, sem argumentos. Esperam `brew` e `asdf` já no PATH.

- [ ] **Step 1: Escrever os testes**

```bash
test_brew() {
  stub brew '[ "$2" != bad ]'; stub have
  printf 'have\n\nbad\nmissing' >"$SETUP/config/brew.txt"
  bash "$SETUP/brew.sh" 2>"$HOME/err"; local status=$?
  check "skips commands that exist" test -z "$(grep 'install have' "$LOG")"
  check "installs the last line without newline" grep -qx 'brew install missing' "$LOG"
  check "ignores blank lines" test "$(grep -c '^brew install' "$LOG")" = 2
  check "warns and reports failure" test "$status" = 1 -a -n "$(grep '^warning: bad' "$HOME/err")"
}
test_node() {
  stub asdf '[ "$1 $2" = "plugin list" ] && echo nodejs; exit 0'
  bash "$SETUP/node.sh"
  check "does not re-add the plugin" test -z "$(grep 'plugin add' "$LOG")"
  check "installs latest" grep -qx 'asdf install nodejs latest' "$LOG"
  check "sets it for the user" grep -qx 'asdf set -u nodejs latest' "$LOG"
}
test_flatpak() {
  stub flatpak 'case "$*" in "info has.app") ;; info*|*gone.app) exit 1 ;; esac'
  printf 'has.app\ngone.app\nnew.app' >"$SETUP/config/flatpak-install.txt"
  bash "$SETUP/flatpak.sh" 2>"$HOME/err"; local status=$?
  check "adds flathub" grep -q 'remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo' "$LOG"
  check "skips installed" test -z "$(grep 'install.*has.app' "$LOG")"
  check "continues after a missing app" grep -q '^flatpak install .*flathub new.app' "$LOG"
  check "reports failure" test "$status" = 1 -a -n "$(grep '^warning: gone.app' "$HOME/err")"
}
```

- [ ] **Step 2: Rodar e ver falhar** — `bash setup/test/unit.sh`; Expected: FAIL em brew, node e flatpak

- [ ] **Step 3: Implementar**

- `brew.sh`: o nome da fórmula é o nome do comando. A instalação do próprio Homebrew sai daqui (vai para a Task 5).
- `node.sh`: um `asdf` que falha encerra com 1.
- `flatpak.sh`: remote e apps em nível de sistema, com `sudo`. Depois do `remote-add`, roda
  `flatpak remote-modify --enable flathub`, porque o Fedora pode trazê-lo desativado. Instala com
  `-y --noninteractive`, um app por vez. Comandos dentro do laço leem de `/dev/null`.

- [ ] **Step 4: Rodar e ver passar** — `bash setup/test/unit.sh && shellcheck setup/*.sh`

- [ ] **Step 5: Commit** — `git commit -m "Install Homebrew packages, Node and Flatpaks one by one"`

### Task 3: `fedora.sh` e `ubuntu.sh`

**Files:**
- Modify: `setup/fedora.sh`
- Create: `setup/ubuntu.sh`
- Test: `setup/test/unit.sh`

**Interfaces:**
- Consumes: `fedora-install.txt`, `fedora-remove.txt`, `ubuntu-install.txt`
- Produces: `setup/fedora.sh`, `setup/ubuntu.sh`, sem argumentos.

- [ ] **Step 1: Escrever os testes**

```bash
test_fedora() {
  stub dnf; stub rpm 'case "$*" in "-E %fedora") echo 44 ;; *gone) exit 1 ;; esac'
  printf 'steam\ngone\n' >"$SETUP/config/fedora-install.txt"
  bash "$SETUP/fedora.sh" 2>"$HOME/err"; local status=$?
  check "enables the COPRs" test "$(grep -cE '^dnf copr enable -y (atim/starship|lilay/topgrade)$' "$LOG")" = 2
  check "enables RPM Fusion" grep -q 'rpmfusion-free-release-44.*rpmfusion-nonfree-release-44' "$LOG"
  check "installs in one transaction" grep -q '^dnf install -y --skip-unavailable steam gone$' "$LOG"
  check "removes unwanted packages" grep -q '^dnf remove -y .*firefox' "$LOG"
  check "names what was not installed" test "$status" = 1 -a -n "$(grep '^warning: gone' "$HOME/err")"
}
test_ubuntu() {
  stub dpkg; stub apt-get; stub apt-cache '[ "$2" = gone ] || echo "  Candidate: 1.0"'
  printf 'fish\ngone\n' >"$SETUP/config/ubuntu-install.txt"
  bash "$SETUP/ubuntu.sh" 2>"$HOME/err"; local status=$?
  check "enables i386 before updating" test "$(grep -n 'add-architecture i386' "$LOG" | head -1 | cut -d: -f1)" -lt "$(grep -n '^apt-get update' "$LOG" | cut -d: -f1)"
  check "leaves out unavailable packages" grep -q '^apt-get install -y fish$' "$LOG"
  check "links fd" test "$(readlink "$HOME/.local/bin/fd")" = /usr/bin/fdfind
  check "names what was not installed" test "$status" = 1 -a -n "$(grep '^warning: gone' "$HOME/err")"
}
```

- [ ] **Step 2: Rodar e ver falhar** — `bash setup/test/unit.sh fedora; bash setup/test/unit.sh ubuntu`

- [ ] **Step 3: Implementar**

- `fedora.sh`: mantém o `dnf.conf` atual e o `dnf autoremove -y` final. RPM Fusion numa só chamada, com
  `https://mirrors.rpmfusion.org/{free,nonfree}/fedora/rpmfusion-{free,nonfree}-release-$(rpm -E %fedora).noarch.rpm`.
  Depois de instalar, confere cada item com `rpm -q --whatprovides`. Falha num COPR gera aviso e segue.
- `ubuntu.sh`: disponível é ter `Candidate` diferente de `(none)` em `apt-cache policy <pacote>`. O
  `apt-get` roda com `DEBIAN_FRONTEND=noninteractive` passado pelo `sudo env`. O stub de `sudo` da
  Task 1 já executa os argumentos, então `env` funciona nele.

- [ ] **Step 4: Rodar e ver passar** — `bash setup/test/unit.sh && shellcheck setup/*.sh`

- [ ] **Step 5: Commit** — `git commit -m "Set up Fedora and Ubuntu packages"`

### Task 4: `appimage.sh`

**Files:**
- Create: `setup/appimage.sh`
- Test: `setup/test/unit.sh`

**Interfaces:**
- Consumes: `appimage.txt` (repo, arquivo, padrão)
- Produces: `setup/appimage.sh`, sem argumentos. Requer o flatpak `it.mijorus.gearlever`.

- [ ] **Step 1: Escrever o teste**

```bash
test_appimage() {
  printf 'o/new new.AppImage new\no/old old.AppImage old_*\no/bad bad.AppImage bad\n' >"$SETUP/config/appimage.txt"
  mkdir -p "$HOME/AppImages"; touch "$HOME/AppImages/old_alpha.appimage"
  stub curl 'case "$*" in *o/bad*) exit 22 ;; esac; while [ "$1" != -o ]; do shift; done; touch "$2"'
  stub flatpak 'case "$*" in *--integrate*) touch "$HOME/AppImages/new.appimage" ;; esac'
  bash "$SETUP/appimage.sh" 2>"$HOME/err"; local status=$?
  check "downloads the latest release" grep -q 'https://github.com/o/new/releases/latest/download/new.AppImage' "$LOG"
  check "integrates without asking" grep -qE 'flatpak run it.mijorus.gearlever --integrate \S+new.AppImage -y' "$LOG"
  check "does not download what is installed" test -z "$(grep 'curl.*o/old' "$LOG")"
  check "sets the source even when installed" grep -qF -- "--set-update-source $HOME/AppImages/old_alpha.appimage --manager GithubUpdater repo=o/old repo_filename=old.AppImage allow_prereleases=false" "$LOG"
  check "reports a failed download" test "$status" = 1 -a -n "$(grep '^warning: o/bad' "$HOME/err")"
}
```

- [ ] **Step 2: Rodar e ver falhar** — `bash setup/test/unit.sh appimage`

- [ ] **Step 3: Implementar**

Instalado é existir `~/AppImages/<padrão>.appimage`. A fonte só pode ser registrada depois de integrar,
com o caminho final, porque o Gear Lever a guarda pelo hash do caminho. Download em `mktemp -d`,
apagado no fim. Fora de `x86_64`: aviso e saída 1. Gear Lever ausente: aviso e saída 1.

- [ ] **Step 4: Rodar e ver passar** — `bash setup/test/unit.sh && shellcheck setup/*.sh`

- [ ] **Step 5: Commit** — `git commit -m "Install AppImages through Gear Lever"`

### Task 5: `install.sh`

**Files:**
- Create: `setup/install.sh`
- Delete: `scripts/bootstrap.sh`
- Modify: `README.md` (seções Setup e Packages)
- Test: `setup/test/unit.sh`

**Interfaces:**
- Consumes: `fedora.sh`, `ubuntu.sh`, `brew.sh`, `node.sh`, `flatpak.sh`, `appimage.sh`, pelo contrato das Global Constraints.
- Produces: `setup/install.sh`. Variáveis para teste: `DOTFILES_REPO` (padrão `leogurja`), `OS_RELEASE` (padrão `/etc/os-release`) e `BREW_PREFIX` (padrão `/home/linuxbrew/.linuxbrew`).

- [ ] **Step 1: Escrever os testes**

O helper `install_env` zera `$BIN` e `$LOG`, recria os stubs padrão e cria um `OS_RELEASE` com `ID=fedora`, um `$BREW_PREFIX/bin/brew` falso, stubs de
`dnf timedatectl gh getent usermod id`, e um `chezmoi` falso cujo
`git -- rev-parse --show-toplevel` devolve um repo com os seis scripts trocados por
`echo "step <nome>" >>"$LOG"`. `run_install` roda `setsid bash <"$SETUP/install.sh"`, portanto sem terminal.

```bash
test_install_order() {
  install_env; run_install
  check "steps in order" diff <(printf 'step %s\n' fedora brew node flatpak appimage) <(grep '^step' "$LOG")
  check "dotfiles after node" test "$(grep -n '^chezmoi apply' "$LOG" | cut -d: -f1)" -gt "$(grep -n '^step node' "$LOG" | cut -d: -f1)"
  check "sets the clock" grep -qx 'timedatectl set-local-rtc 1' "$LOG"
}
test_install_refuses() {
  install_env; echo ID=arch >"$OS_RELEASE"
  check "unsupported distro" test "$(run_install >/dev/null 2>&1; echo $?)" = 1
  install_env; stub id 'echo 0'
  check "root" test "$(run_install >/dev/null 2>&1; echo $?)" = 1
  install_env; stub sudo 'exit 1'
  check "sudo denied" test "$(run_install >/dev/null 2>&1; echo $?)" = 1
  check "nothing installed" test -z "$(grep -E '^(dnf|step)' "$LOG")"
}
test_install_truncated() {
  install_env; head -c "$(($(wc -c <"$SETUP/install.sh") - 10))" "$SETUP/install.sh" | bash 2>/dev/null
  check "runs nothing" test ! -s "$LOG"
}
test_install_continues() {
  install_env; echo 'echo "step node" >>"$LOG"; exit 1' >"$REPO/setup/node.sh"
  out=$(run_install 2>&1); local status=$?
  check "later steps still run" grep -qx 'step appimage' "$LOG"
  check "exits nonzero and names the step" test "$status" = 1 -a -n "$(tail -5 <<<"$out" | grep Node)"
}
test_install_first_apply() {
  install_env; CHEZMOI_STATE='{}' run_install
  check "forces while nothing was ever applied" grep -qx 'chezmoi apply --force' "$LOG"
  : >"$LOG"; CHEZMOI_STATE='{"/x":{}}' run_install
  check "keeps local edits afterwards" grep -qx 'chezmoi apply' "$LOG"
}
test_install_existing_brew() {
  install_env; run_install
  check "does not reinstall Homebrew" test -z "$(grep 'Homebrew/install' "$LOG")"
}
```

O `chezmoi` falso responde a `state get-bucket --bucket=entryState` com `$CHEZMOI_STATE`.

- [ ] **Step 2: Rodar e ver falhar** — `bash setup/test/unit.sh install`

- [ ] **Step 3: Implementar**

Tudo dentro de `main()`, chamada na última linha. `run_step <nome> <comando...>` imprime o título, roda e
guarda o nome em `failed` se falhar. Na ordem do spec:

1. Checagens; `sudo -v`; renovação do sudo em segundo plano, encerrada por `trap … EXIT`.
2. Pacotes base (fatal). Fedora: `curl git flatpak gh chezmoi gcc gcc-c++ make procps-ng file`. Ubuntu: `curl git flatpak gh build-essential procps file`.
3. Relógio.
4. `gh auth status`; se falhar e `/dev/tty` abrir, `gh auth login --hostname github.com --git-protocol https --web </dev/tty`. Https porque o clone do chezmoi é https e assim o `git push` funciona sem chave SSH.
5. Homebrew (fatal): instala só se `$BREW_PREFIX/bin/brew` não existe, com `NONINTERACTIVE=1` e o instalador oficial. Carrega `brew shellenv`. Sem `chezmoi`, `brew install chezmoi`.
6. Repo (fatal): `chezmoi init "$DOTFILES_REPO"` se `chezmoi git -- rev-parse --show-toplevel` falhar.
7. `fedora.sh` ou `ubuntu.sh`; depois `brew.sh`.
8. Exporta `ASDF_CONFIG_FILE`, `ASDF_DATA_DIR` e os shims no PATH com os valores de `home/dot_bashrc`; `node.sh`.
9. Dotfiles: `--force` só se `chezmoi state get-bucket --bucket=entryState` devolver `{}`. Em seguida
   `chezmoi verify`; se falhar, a etapa conta como falha, porque sem terminal o apply pula arquivos em silêncio.
10. Shell: pulado se o de `getent passwd` termina em `/fish`. Senão registra `command -v fish` em `/etc/shells` se faltar e roda `sudo usermod -s`.
11. `flatpak.sh`, `appimage.sh`, resumo das falhas e aviso para sair e entrar de novo na sessão.

README: Setup mostra o comando do spec e diz que serve para Fedora e Ubuntu e pode ser repetido; Packages
aponta para `setup/config/` e `./setup/dump.sh`.

- [ ] **Step 4: Rodar e ver passar**

Run: `bash setup/test/unit.sh && shellcheck setup/*.sh && git grep -nE 'packages/|scripts/(setup|dump|bootstrap)' -- README.md setup scripts`
Expected: tudo `ok`; shellcheck e grep sem saída

- [ ] **Step 5: Commit** — `git commit -m "Add one-command machine setup"`

### Task 6: Teste de ponta a ponta em containers

**Files:**
- Create: `setup/test/container.sh`

**Interfaces:**
- Consumes: `setup/install.sh`, `DOTFILES_REPO`
- Produces: `setup/test/container.sh fedora|ubuntu`, que sai com 0 se as checagens passam.

- [ ] **Step 1: Escrever o teste**

Imagens `registry.fedoraproject.org/fedora:44` e `docker.io/library/ubuntu:26.10`, com systemd
(`--systemd=always`) e um usuário comum com sudo sem senha. Dentro do container, uma cópia do repo
commitada com listas curtas: `fish starship topgrade` (Fedora) ou `fish starship fd-find` (Ubuntu),
`witr` e `asdf` no Homebrew, um flatpak pequeno e `appimage.txt` vazio. `DOTFILES_REPO` aponta para
ela. Roda em segundo plano com log em arquivo e nome de container próprio, removido no fim.

Checagens depois de `bash <install.sh`, como o usuário:
- `node`, `npx`, `asdf`, `chezmoi`, `fish`, `starship` e `topgrade` respondem a `--version` num `fish -lc`
- `~/.bashrc` é igual a `home/dot_bashrc`, e `~/.agents/skills` tem 49 pastas
- o shell em `/etc/passwd` termina em `/fish`
- o resumo só cita etapas que não funcionam em container: login do GitHub, relógio e, se o sandbox impedir, flatpak e AppImage
- a segunda execução termina, não reinstala o Homebrew nem usa `--force`

- [ ] **Step 2: Rodar as duas distros ao mesmo tempo**

Run: `bash setup/test/container.sh fedora & bash setup/test/container.sh ubuntu & wait`
Expected: as duas com 0. Corrigir nos scripts o que falhar, com um teste em `unit.sh` para cada correção.

- [ ] **Step 3: Conferir os AppImages nesta máquina, só com autorização do Leonardo**

Run: `bash setup/appimage.sh && flatpak run it.mijorus.gearlever --list-updates`
Expected: nada é baixado, porque os dois já existem; Orca e T3 Code passam a listar uma atualização.

- [ ] **Step 4: Commit** — `git commit -m "Test the machine setup in containers"`

## Só dá para conferir depois

- O comando com a URL do GitHub: depois do push.
- Login do GitHub, relógio, Steam e Gear Lever do zero: na próxima máquina real.
