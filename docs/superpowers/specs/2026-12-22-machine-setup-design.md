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

**Origem das ferramentas de terminal:** pacote da distro primeiro, `go install` para o que falta.
Homebrew foi descartado: no Fedora serviria só para o asdf e o witr. O Go vem da distro, nunca do
asdf, para não haver ciclo.

## Arquivos

```
setup/
  install.sh      entrada do curl | bash; substitui scripts/bootstrap.sh
  fedora.sh       COPRs, RPM Fusion, dnf e remoções
  ubuntu.sh       apt, snap e binário do topgrade
  go.sh           ferramentas via go install
  node.sh         asdf + nodejs
  flatpak.sh      Flathub + apps
  dump.sh         regrava as listas a partir da máquina
  dump/
  config/
    fedora-install.txt  fedora-remove.txt  ubuntu-install.txt  go.txt  flatpak-install.txt
```

`packages/`, `scripts/setup/`, `scripts/dump*` e `scripts/bootstrap.sh` deixam de existir.
Os consertos avulsos (`fix-pwa-icons`, `gdm-display-settings`, trackpad) continuam em `scripts/`.
O README passa a mostrar o comando acima.

| Ferramenta | Fedora | Ubuntu 26.10 | Quem atualiza |
|---|---|---|---|
| fish, gh, ripgrep, cloc | dnf | apt | dnf / apt |
| fd | dnf | apt, com link `fd` | dnf / apt |
| starship | COPR | apt | dnf / apt |
| chezmoi | dnf | snap `--classic` | dnf / snapd |
| topgrade | COPR | binário oficial em `~/.local/bin` | dnf / ele mesmo |
| witr | go install | apt | gup / apt |
| asdf, gup | go install | go install | gup |

Conferido em containers em 22/12/2026, inclusive a autoatualização do topgrade. O chezmoi não
aceita `go install` (o `go.mod` dele usa `replace`). Falta testar o snap numa máquina real.

**Dotfiles que mudam:** entra `~/go/bin` no PATH do fish e do bash; saem `conf.d/brew.fish` e a
seção `[brew]` do topgrade. O Fedora fixa `GOTOOLCHAIN=local`; o setup troca para `auto`, para o
`gup` poder compilar versões que pedem um Go mais novo.

**Máquina atual:** hoje o asdf e o witr vêm do Homebrew. Eles são instalados pelo Go antes de o
`brew.fish` sair. Desinstalar o Homebrew fica a critério do Leonardo.

## Etapas

1. **Checagens.** Recusa root e qualquer `ID` em `/etc/os-release` diferente de `fedora` e `ubuntu`.
   Pede o sudo uma vez e o mantém ativo até o fim.
2. **Pacotes base:** curl, git, flatpak, gh, golang e chezmoi.
3. **Relógio:** `timedatectl set-local-rtc 1` (dual boot com Windows).
4. **GitHub:** `gh auth login`, pulado se já houver login. Sem terminal, avisa e segue.
5. **Repo:** `chezmoi init leogurja`, sem aplicar ainda. Se já existe, usa o que está lá.
6. **Pacotes da distro.**
   - Fedora: ajusta o `dnf.conf`, ativa os COPRs (starship e topgrade) e o RPM Fusion (free e
     nonfree, exigido pelo Steam), instala `fedora-install.txt` e remove `fedora-remove.txt`.
   - Ubuntu: instala `ubuntu-install.txt`, o topgrade e o link do `fd`.
7. **Ferramentas em Go:** instala de `go.txt` as que ainda não existem.
8. **Node:** plugin nodejs do asdf, versão mais nova, definida como padrão do usuário.
9. **Dotfiles:** `chezmoi apply`. Ele já instala as skills com `npx skills`, por isso vem depois do Node.
10. **Shell padrão:** o fish instalado. Pulado se o shell já é um fish.
11. **Flatpaks** por último, por ser a parte mais demorada.

## Regras

- **Falhas:** as etapas 1, 2 e 5 interrompem o script. As outras avisam e seguem. No fim sai um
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

- Etapa 10 (fish como shell padrão): sem ela, o terminal abre em bash.
- As versões do apt podem ser antigas (gh 2.46 no Ubuntu); aceito em troca da atualização automática.
- "Versão mais nova" do Node é a última, não a LTS.
- Steam, gamescope, `distrobox` e `podman-compose` continuam só na lista do Fedora.
- A remoção de pacotes do Fedora também é automática, como já era no `bootstrap.sh`.
- O `.tool-versions` não entra no repo, para cada máquina pegar a versão mais nova.

## A cargo de quem implementa

Formato das mensagens e como compartilhar código entre os scripts.
