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
  apt.sh          pacotes do apt; só Debian, Ubuntu e afins
  brew.sh         completa pelo Homebrew o que faltou
  node.sh         asdf + nodejs
  fedora.sh       COPRs, RPM Fusion, dnf e remoções; só Fedora
  dump.sh         regrava as listas a partir da máquina
  dump/
  config/
    apt-install.txt  brew.txt  fedora-install.txt  fedora-remove.txt  flatpak-install.txt
```

`packages/`, `scripts/setup/`, `scripts/dump*` e `scripts/bootstrap.sh` deixam de existir.
Os consertos avulsos (`fix-pwa-icons`, `gdm-display-settings`, trackpad) continuam em `scripts/`.
O README passa a mostrar o comando acima.

**De onde vem cada pacote.** Primeiro o gerenciador da distro, que instala e atualiza sozinho;
o Homebrew só completa. O `brew.txt` lista todas as ferramentas de terminal, e o `brew.sh`
instala apenas aquelas cujo comando ainda não existe. Disponibilidade conferida em 22/12/2026:

| Ferramenta | Fedora 44 | Debian estável | Ubuntu 26.04 | Ubuntu 24.04 |
|---|---|---|---|---|
| fish, gh, ripgrep, cloc | dnf | apt | apt | apt |
| fd | dnf | brew | brew | brew |
| chezmoi | dnf | brew | brew | brew |
| starship | COPR | apt | apt | brew |
| topgrade | COPR | brew | brew | brew |
| witr | brew | brew | apt | brew |
| asdf | brew | brew | brew | brew |

O `fd` do apt instala o comando como `fdfind`, por isso ali vem do Homebrew. Pacote do
`apt-install.txt` que a versão da distro não tem é ignorado e cai no Homebrew.
Nada é desinstalado das máquinas atuais.

## Etapas

1. **Checagens.** Recusa root, sistema sem systemd e sistema sem `apt`/`dnf`. Pede o sudo uma
   vez e o mantém ativo até o fim.
2. **Pacotes base** pelo gerenciador: curl, git, flatpak e o que o Homebrew exige para compilar.
3. **Relógio:** `timedatectl set-local-rtc 1` (dual boot com Windows).
4. **Homebrew**, sempre instalado por causa do asdf. Chezmoi e gh vêm da distro ou, se faltarem, dele.
5. **GitHub:** `gh auth login`, pulado se já houver login. Sem terminal, avisa e segue.
6. **Repo:** `chezmoi init leogurja`, sem aplicar ainda. Se já existe, usa o que está lá.
7. **Pacotes da distro.**
   - `ID=fedora` em `/etc/os-release`: `fedora.sh` ajusta o `dnf.conf`, ativa os COPRs (starship e
     topgrade) e o RPM Fusion (free e nonfree, exigido pelo Steam), instala `fedora-install.txt`
     e remove `fedora-remove.txt`.
   - Com `apt`: `apt.sh` instala `apt-install.txt`.
   - Outra distro com `dnf`: nada aqui, o Homebrew cobre tudo.
8. **Homebrew:** instala de `brew.txt` só o que ainda falta.
9. **Node:** plugin nodejs do asdf, versão mais nova, definida como padrão do usuário.
10. **Dotfiles:** `chezmoi apply`. Ele já instala as skills com `npx skills`, por isso vem depois do Node.
11. **Shell padrão:** o fish instalado, registrado em `/etc/shells` se preciso. Pulado se o shell já é um fish.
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
- As versões do apt podem ser antigas (gh 2.46 no Debian e no Ubuntu); aceito em troca da atualização automática.
- "Versão mais nova" do Node é a última, não a LTS.
- `distrobox` e `podman-compose` continuam só na lista do Fedora.
- A remoção de pacotes do Fedora também é automática, como já era no `bootstrap.sh`.
- O `.tool-versions` não entra no repo, para cada máquina pegar a versão mais nova.

## A cargo de quem implementa

Nomes dos pacotes por gerenciador, formato das mensagens e como compartilhar código entre os scripts.
