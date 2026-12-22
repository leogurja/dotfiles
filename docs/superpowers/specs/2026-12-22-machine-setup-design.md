# Setup de máquina nova com um comando

```bash
curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/setup/install.sh | bash
```

## Intenção

Sair de um sistema recém-instalado para o ambiente do Leonardo com um comando, sem supor
distro nem desktop. Hoje o `scripts/bootstrap.sh` só funciona no Fedora e exige o repo já baixado.

**Objetivos**
- Funcionar em qualquer distro com systemd e `apt` ou `dnf`.
- Poder rodar de novo sem estragar nada; cada etapa também roda sozinha.
- Pedir interação só no começo: senha do sudo e login do GitHub.

**Fora do escopo**
- Outros gerenciadores de pacotes, distros imutáveis, rodar como root.
- Configurar o desktop (GNOME, KDE).

**Seria um fracasso se** uma etapa falhasse em silêncio, ou se um app fora do ar impedisse o resto.

## Abordagens

- **A. Entrada pequena + scripts do repo (escolhida).** `install.sh` faz o mínimo até baixar o
  repo e chama os scripts dele. Etapas repetíveis e listas em um lugar só; a lógica fica em vários arquivos.
- **B. Um arquivo só.** Fácil de ler, mas não dá para repetir uma etapa e duplica scripts existentes.
- **C. Tudo em scripts do chezmoi.** Listas aplicadas sozinhas, mas um `chezmoi apply` comum
  passa a demorar e a pedir senha.

## Arquivos

```
setup/
  install.sh      entrada do curl | bash; substitui scripts/bootstrap.sh
  flatpak.sh      Flathub + apps
  brew.sh         pacotes do Homebrew
  node.sh         asdf + nodejs
  fedora.sh       RPM Fusion, dnf e remoções; só Fedora
  dump.sh         regrava as listas a partir da máquina
  dump/
  config/
    brew.txt  flatpak-install.txt  fedora-install.txt  fedora-remove.txt
```

`packages/`, `scripts/setup/`, `scripts/dump*` e `scripts/bootstrap.sh` deixam de existir.
Os consertos avulsos (`fix-pwa-icons`, `gdm-display-settings`, trackpad) continuam em `scripts/`.
O README passa a mostrar o comando acima.

**`brew.txt`:** asdf, chezmoi, cloc, fd, fish, gh, ripgrep, starship, topgrade, witr.
Os que estavam em `fedora-install.txt` saem de lá. **Em aberto:** os COPRs (starship e topgrade)
só fazem sentido se, no Fedora, esses dois vierem do dnf em vez do Homebrew.
Nada é desinstalado das máquinas atuais.

## Etapas

1. **Checagens.** Recusa root, sistema sem systemd e sistema sem `apt`/`dnf`. Pede o sudo uma
   vez e o mantém ativo até o fim.
2. **Pacotes base** pelo gerenciador: curl, git, flatpak e o que o Homebrew exige para compilar.
3. **Relógio:** `timedatectl set-local-rtc 1` (dual boot com Windows).
4. **Homebrew**, e por ele chezmoi e gh.
5. **GitHub:** `gh auth login`, pulado se já houver login. Sem terminal, avisa e segue.
6. **Repo:** `chezmoi init leogurja`, sem aplicar ainda. Se já existe, usa o que está lá.
7. **Fedora**, só se `ID=fedora` em `/etc/os-release`; nas outras distros, inclusive derivadas,
   é pulada. Roda `fedora.sh`: ajusta o `dnf.conf`, ativa o RPM Fusion (free e nonfree, exigido
   pelo Steam), instala `fedora-install.txt` e remove `fedora-remove.txt`.
8. **Pacotes** de `brew.txt`.
9. **Node:** plugin nodejs do asdf, versão mais nova, definida como padrão do usuário.
10. **Dotfiles:** `chezmoi apply`. Ele já instala as skills com `npx skills`, por isso vem depois do Node.
11. **Shell padrão:** fish do Homebrew, registrado em `/etc/shells`. Pulado se o shell já é um fish.
12. **Flatpaks** por último, por ser a parte mais demorada.

## Regras

- **Falhas:** as etapas 1, 2, 4 e 6 interrompem o script. As outras avisam e seguem. No fim sai um
  resumo do que falhou, e o código de saída é diferente de zero se algo falhou.
- **Flatpaks um a um**, sempre do Flathub, para um app removido (o IRPF muda todo ano) não travar os outros.
- **Dotfiles existentes:** a distro já cria um `.bashrc`, e sem terminal o `chezmoi apply` o pula
  em silêncio. Logo após clonar o repo, o apply usa `--force`; nas execuções seguintes, não, para
  preservar edições locais.
- **`curl | bash`:** o corpo fica numa função chamada na última linha, para um download cortado não
  executar pela metade. O que precisa de teclado lê de `/dev/tty`.

## Teste

Shellcheck, e o script rodando do zero em containers Fedora e Debian/Ubuntu com systemd, com
lista de flatpaks reduzida, mais uma segunda execução. Login do GitHub e relógio real só dá para
conferir numa máquina de verdade.

## Decisões minhas, para conferir

- Etapa 11 (fish como shell padrão): sem ela, o terminal abre em bash, sem Homebrew no PATH.
- "Versão mais nova" do Node é a última, não a LTS.
- `distrobox` e `podman-compose` continuam só na lista do Fedora.
- A remoção de pacotes do Fedora também é automática, como já era no `bootstrap.sh`.
- O `.tool-versions` não entra no repo, para cada máquina pegar a versão mais nova.

## A cargo de quem implementa

Nomes dos pacotes por gerenciador, formato das mensagens e como compartilhar código entre os scripts.
