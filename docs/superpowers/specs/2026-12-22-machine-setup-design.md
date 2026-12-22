# Setup de máquina nova com um comando

```bash
curl -fsSL https://raw.githubusercontent.com/leogurja/dotfiles/master/setup/install.sh | bash
```

## Intenção

Sair de um sistema recém-instalado para o ambiente do Leonardo com um comando, no Fedora ou no
Ubuntu (26.10 em diante), com qualquer desktop. Hoje o `scripts/bootstrap.sh` só funciona no Fedora e exige o repo já baixado.

**Objetivos**
- Funcionar no Fedora e no Ubuntu.
- Tudo que instala tem atualização automática pelo `topgrade`.
- Poder rodar de novo sem estragar nada; cada etapa também roda sozinha.
- Pedir interação só no começo: senha do sudo e login do GitHub.

**Fora do escopo**
- Outras distros (o script para com um aviso), Fedora Atomic, rodar como root.
- Configurar o desktop (GNOME, KDE).

**Seria um fracasso se** uma etapa falhasse em silêncio, ou se um app fora do ar impedisse o resto.

## Abordagens

- **A. Entrada pequena + scripts do repo (escolhida).** `install.sh` faz o mínimo até baixar o
  repo e chama os scripts dele. Etapas repetíveis e listas em um lugar só; a lógica fica em vários arquivos.
- **B. Um arquivo só.** Fácil de ler, mas não dá para repetir uma etapa e duplica scripts existentes.
- **C. Tudo em scripts do chezmoi.** Listas aplicadas sozinhas, mas um `chezmoi apply` comum
  passa a demorar e a pedir senha.

**De onde vem cada coisa**, nesta ordem de preferência:

1. Flatpak, para apps de desktop
2. AppImage, para apps de desktop que não estão no Flathub
3. dnf ou apt
4. Homebrew, só para o que sobrar

Exceção: o Steam vem do pacote da distro, porque o Flatpak dele não funciona tão bem.

`go install` foi avaliado e funciona para o asdf e o witr, mas o Homebrew foi preferido.

## Arquivos

```
setup/
  install.sh      entrada do curl | bash; substitui scripts/bootstrap.sh
  fedora.sh       COPRs, RPM Fusion, dnf e remoções
  ubuntu.sh       apt
  brew.sh         completa pelo Homebrew o que faltou
  node.sh         asdf + nodejs
  flatpak.sh      Flathub + apps
  appimage.sh     baixa AppImages e integra pelo Gear Lever
  dump.sh         regrava as listas a partir da máquina
  dump/
  config/
    fedora-install.txt  fedora-remove.txt  ubuntu-install.txt
    brew.txt  flatpak-install.txt  appimage.txt
```

`packages/`, `scripts/setup/`, `scripts/dump*` e `scripts/bootstrap.sh` deixam de existir.
Os consertos avulsos (`fix-pwa-icons`, `gdm-display-settings`, trackpad) continuam em `scripts/`.
O README passa a mostrar o comando acima.

| Ferramenta de terminal | Fedora | Ubuntu 26.10 |
|---|---|---|
| fish, gh, ripgrep, cloc | dnf | apt |
| fd | dnf | apt, com link `fd` |
| starship | COPR | apt |
| chezmoi | dnf | Homebrew |
| topgrade | COPR | Homebrew |
| witr | Homebrew | apt |
| asdf | Homebrew | Homebrew |

O `brew.txt` lista chezmoi, topgrade, witr e asdf; o `brew.sh` pula os que já têm comando no sistema.

**AppImages** (`appimage.txt`, uma linha por app com repo do GitHub e nome do arquivo): Orca
(`stablyai/orca`) e T3 Code (`pingdotgg/t3code`). O `appimage.sh` baixa a última release, integra
com `gearlever --integrate -y` e registra o GitHub como fonte de atualização. Só x86_64.

**Atualização:** o `topgrade` cobre tudo: dnf/apt, Homebrew, Flatpak, asdf e AppImages, estes
pela etapa `gearlever`.

## Etapas

1. **Checagens.** Recusa root e qualquer `ID` em `/etc/os-release` diferente de `fedora` e `ubuntu`.
   Pede o sudo uma vez e o mantém ativo até o fim.
2. **Pacotes base** pelo gerenciador da distro: curl, git, flatpak, gh e o que o Homebrew exige para compilar.
3. **Relógio:** `timedatectl set-local-rtc 1` (dual boot com Windows).
4. **GitHub:** `gh auth login`, pulado se já houver login. Sem terminal, avisa e segue.
5. **Homebrew**, sempre instalado por causa do asdf. Chezmoi vem do dnf ou, no Ubuntu, dele.
6. **Repo:** `chezmoi init leogurja`, sem aplicar ainda. Se já existe, usa o que está lá.
7. **Pacotes da distro.**
   - Fedora: ajusta o `dnf.conf`, ativa os COPRs (starship e topgrade) e o RPM Fusion (free e
     nonfree, de onde vem o Steam), instala `fedora-install.txt` e remove `fedora-remove.txt`.
   - Ubuntu: ativa a arquitetura i386 (exigida pelo Steam), instala `ubuntu-install.txt` e cria o
     link do `fd`.
8. **Homebrew:** instala de `brew.txt` o que ainda falta.
9. **Node:** plugin nodejs do asdf, versão mais nova, definida como padrão do usuário.
10. **Dotfiles:** `chezmoi apply`. Ele já instala as skills com `npx skills`, por isso vem depois do Node.
11. **Shell padrão:** o fish instalado. Pulado se o shell já é um fish.
12. **Flatpaks**, no fim por ser a parte mais demorada.
13. **AppImages**, depois dos flatpaks porque o Gear Lever é um deles.

## Regras

- **Falhas:** as etapas 1, 2, 5 e 6 interrompem o script. As outras avisam e seguem. No fim sai um
  resumo do que falhou, e o código de saída é diferente de zero se algo falhou.
- **Flatpaks um a um**, sempre do Flathub, para um app removido (o IRPF muda todo ano) não travar os outros.
- **Dotfiles existentes:** a distro já cria um `.bashrc`, e sem terminal o `chezmoi apply` o pula
  em silêncio. Logo após clonar o repo, o apply usa `--force`; nas execuções seguintes, não, para
  preservar edições locais.
- **`curl | bash`:** o corpo fica numa função chamada na última linha, para um download cortado não
  executar pela metade. O que precisa de teclado lê de `/dev/tty`.

## Teste

Shellcheck, e o script rodando do zero em containers Fedora 44 e Ubuntu 26.10 com systemd, com
lista de flatpaks reduzida, mais uma segunda execução. Login do GitHub e relógio real só dá para
conferir numa máquina de verdade.

## Decisões minhas, para conferir

- Etapa 11 (fish como shell padrão): sem ela, o terminal abre em bash.
- As versões do apt podem ser antigas (gh 2.46 no Ubuntu); aceito em troca da atualização automática.
- "Versão mais nova" do Node é a última, não a LTS.
- No Ubuntu, o Steam vem do apt (`steam-installer`), pela mesma razão do dnf no Fedora.
- Gamescope, `distrobox` e `podman-compose` continuam só na lista do Fedora.
- A remoção de pacotes do Fedora também é automática, como já era no `bootstrap.sh`.
- O `.tool-versions` não entra no repo, para cada máquina pegar a versão mais nova.

## Falta conferir na implementação

- Se o Gear Lever integra e registra a fonte de atualização sem sessão gráfica.
- Se o `steam-installer` instala sem perguntas no Ubuntu 26.10.
- Se os AppImages precisam de `libfuse2` no Ubuntu.

## A cargo de quem implementa

Formato das mensagens e como compartilhar código entre os scripts.
