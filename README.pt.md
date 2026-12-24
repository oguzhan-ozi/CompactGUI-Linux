# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Aplicativo nativo GTK4 / libadwaita que reduz jogos, programas e pastas com a compressão transparente do Btrfs. Os arquivos continuam funcionando como antes. Escrito do zero para Linux a partir da ideia do [CompactGUI](https://github.com/IridiumIO/CompactGUI) para Windows.

> Projeto comunitário não oficial, sem vínculo com o CompactGUI ou a IridiumIO.

> **Requer uma unidade Btrfs** (padrão no Fedora, openSUSE, CachyOS, Garuda…). ext4, XFS e NTFS não têm compressão transparente.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Pasta">
  <img src="docs/screenshot-steam.png" width="32%" alt="Biblioteca Steam">
  <img src="docs/screenshot-watched.png" width="32%" alt="Pastas monitoradas">
</p>

## Recursos

- **Sem permissão de administrador:** o conteúdo e as datas de modificação não mudam
- **Estimativa prévia** do tamanho nos quatro modos (LZO, ZSTD 3, 9 e 15); ZSTD 9 e 15 requerem Linux 6.15 ou mais recente
- **Biblioteca Steam** (nativa, Flatpak e Snap) com a economia possível de cada jogo
- **Pastas monitoradas:** as atualizações são comprimidas de novo na sua ausência ou em horário programado
- **Arquivos compartilhados com snapshots** são detectados e ignorados, pois comprimi-los ocuparia mais espaço
- **Arquivos idênticos armazenados uma só vez**, após comparação byte a byte pelo kernel
- **Mai** (“Made with ai”): método próprio que testa cada bloco de 128 KiB e compartilha blocos repetidos entre arquivos; Linux 6.15 ou mais recente
- **9 idiomas de interface** e pacotes `.deb`, `.rpm` e `AppImage`

## Instalação

Baixe os pacotes na página [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest).

**Debian 13+ / Ubuntu 24.04+ / Mint 22+**

```bash
sudo apt install ./compactgui-linux_1.2.0_all.deb
```

**Fedora**

```bash
sudo dnf install ./compactgui-linux-1.2.0-1.noarch.rpm
```

**openSUSE**

```bash
sudo zypper install --allow-unsigned-rpm ./compactgui-linux-1.2.0-1.noarch.rpm
```

**AppImage** (x86_64)

```bash
chmod +x CompactGUI-Linux-1.2.0-x86_64.AppImage
./CompactGUI-Linux-1.2.0-x86_64.AppImage
```

**A partir do código-fonte**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

O AppImage traz o próprio GTK e também funciona em distribuições antigas.

## Uso

1. Escolha uma pasta, solte-a na janela ou abra **Biblioteca Steam**.
2. Compare os modos e clique em **Comprimir**.
3. **Descomprimir** desfaz tudo.

## Desenvolvedor

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## Licença

GPL-3.0, veja [`LICENSE`](LICENSE). A ideia e os resultados da comunidade vêm do [CompactGUI](https://github.com/IridiumIO/CompactGUI).
