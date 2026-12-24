# Lago: tema completo para Zorin OS

Um lago de lanternas de papel, da inicialização ao terminal, para o **Zorin OS 17 e 18** (Core e Pro, GNOME). Também
roda no **Ubuntu 24.04** (experimental: o painel é o Ubuntu Dock e o tema base é o Yaru). Os Efeitos do Lago precisam do
GNOME 45 ou mais novo (Zorin 18 e Ubuntu 24.04).

![Papel de parede: lago à noite, com lanternas](build/preview/lago-noite.png)

## O que muda

| Etapa | O que você vê |
|---|---|
| **Menu de boot (GRUB)** | Uma lanterna boiando no lago e a pergunta "Por onde vamos hoje?", com a opção escolhida acesa. Enquanto o sistema carrega, uma lanterna em texto |
| **Tela de carregamento (Plymouth)** | Uma lanterna apagada acende, o reflexo mexe na água, vagalumes sobem e nove lanterninhas vão acendendo com o progresso. Ao desligar, elas apagam uma a uma e fica "Até logo". Também cobre a senha do disco criptografado |
| **Login e bloqueio** | O lago calmo ao fundo, campo de senha redondo, cursor e fonte do tema |
| **Janelas e painel** | Tons de água, luz âmbar nos destaques e cantos redondos em GTK 3, GTK 4, libadwaita, painel, menus, Alt+Tab, notificações e volume |
| **Ícones** | Pastas verde-água (Papirus), lanterna no menu iniciar e ícone próprio para o terminal |
| **Cursores** | 20 cursores de papel com contorno de tinta (o de "carregando" é animado) e mais de 80 apelidos |
| **Sons** | Kalimba e gotas d'água: entrada e saída da sessão, avisos, USB, volume, captura de tela |
| **Papéis de parede** | 5 fundos em 2560×1440: noite, entardecer, amanhecer, uma lanterna e login |
| **Terminal** | Perfil "Lago" no GNOME Terminal, prompt com a branch do git e boas-vindas com dados do sistema |
| **Nome e logo** | "Lago OS" no GRUB e em Configurações > Sobre; lanterna no botão do menu do Zorin |
| **Efeitos do Lago** | As janelas abrem e fecham como um reflexo na água, a visão geral ondula e, de vez em quando, vagalumes passam pelo fundo |
| **Fontes** | Alegreya, Alegreya Sans e IBM Plex Mono. Já vêm no tema: nada é baixado |

## Instalar

1. Copie a pasta `ArasakaZorin` (ou o `ArasakaZorin.tar.gz`) para o Zorin.
2. No terminal, dentro da pasta:

```bash
tar xzf ArasakaZorin.tar.gz && cd ArasakaZorin
```

```bash
./install.sh
```

3. Rode **sem sudo**. Ele pede a senha quando precisa.
4. Reinicie o computador para ver tudo, do GRUB até o desktop.

### Opções

| Opção | Efeito |
|---|---|
| `--sem-grub` | Não mexe no GRUB |
| `--sem-plymouth` | Não troca a tela de carregamento |
| `--sem-login` | Não mexe na tela de login |
| `--sem-terminal` | Não mexe no bash nem no perfil do terminal |
| `--sem-sons` | Não troca os sons |
| `--sem-efeitos` | Não instala os Efeitos do Lago |
| `--sem-grub-log` | Não mostra a lanterna na caixa do GRUB enquanto o sistema carrega |
| `--manter-nome` | Mantém o nome "Zorin OS" no GRUB e em Configurações > Sobre |
| `--grub-oculto` | Mantém o menu do GRUB escondido (o Zorin esconde por padrão; o tema mostra o menu por 5 s) |
| `-y` | Não pede confirmação |

## Desinstalar

```bash
./uninstall.sh
```

Restaura as configurações antigas, o GRUB, o Plymouth e a tela de login a partir dos backups em
`/var/lib/arasaka-theme` e `~/.config/arasaka`.

## Atualizar da versão antiga

Rode `./install.sh` por cima: ele troca tudo e mantém os backups que já existiam. As pastas e nomes internos do sistema
continuam `arasaka` (por exemplo `/usr/share/themes/Arasaka`), porque a Central e o desinstalador procuram por eles. Por
isso o app Ajustes ainda mostra "Arasaka" na lista de temas.

## Dicas

- Para ver as boas-vindas de novo no terminal, rode `lago`.
- Para desligar as boas-vindas, coloque `export ARASAKA_BANNER=0` no `~/.bashrc`, antes do bloco do tema.
- Para ver, ligar ou desligar os efeitos sem sair da sessão, rode `lago-fx`. `lago-fx off` desliga tudo, `lago-fx on`
  liga tudo e `lago-fx fundo off` (ou `janelas`, `visao`) mexe num efeito só. Eles aparecem depois do primeiro login.
- Para trocar o papel de parede, vá em Configurações > Fundo, onde aparecem os 5 fundos do Lago.
- Se você mudar o tema pelo app **Aparência do Zorin**, ele sobrescreve este. Para voltar, rode `./install.sh` de novo.
- Os apps Flatpak com libadwaita também mudam de cor. Apps GTK 3 em Flatpak mantêm o tema padrão.

## Pré-visualizar sem reiniciar

```bash
build/preview_plymouth.sh /tmp/ply boot 6
```

roda a tela de carregamento numa janela (sem senha: o Plymouth fica isolado com `bwrap`, e o renderizador X11 é
baixado com `apt download`) e salva prints em `/tmp/ply`; `python3 build/xwd2png.py /tmp/ply` converte para PNG.
Troque `boot` por `shutdown` para ver o desligamento. `build/preview_grub.sh /tmp/grub` abre o menu de boot numa máquina
virtual (QEMU) e `build/test_fx_headless.sh /tmp/fx` testa os efeitos num GNOME Shell sem tela.

## Regenerar as imagens (opcional)

Imagens, cursores, sons e a lanterna em texto são gerados por `build/build_assets.py`, que só precisa do Pillow:

```bash
python3 build/build_assets.py
```

Para mudar textos, cores ou posições, edite o script e rode de novo.

## Estrutura

```
install.sh / uninstall.sh
build/build_assets.py         gerador de imagens, cursores e sons
theme/
  backgrounds/                papéis de parede + XML para Configurações > Fundo
  grub/arasaka/               tema do GRUB (theme.txt gerado na instalação)
  plymouth/arasaka/           tela de carregamento
  gtk/Arasaka/                cores para GTK 3, GTK 4 e libadwaita
  shell/arasaka-shell.css     painel, menus, visão geral e tela de login
  extension/arasaka-fx@...    Efeitos do Lago
  bin/lago-fx                 liga e desliga os efeitos
  icons/ cursors/ sounds/     ícones, cursores Xcursor, sons
  terminal/                   prompt, boas-vindas, lanterna em texto, paleta do Ptyxis
  fonts/                      Alegreya, Alegreya Sans e IBM Plex Mono (licença OFL)
```
