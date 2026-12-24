# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Application GTK4 / libadwaita native qui réduit la taille des jeux, programmes et dossiers grâce à la compression transparente de Btrfs. Les fichiers fonctionnent exactement comme avant. Écrite de zéro pour Linux d'après l'idée de [CompactGUI](https://github.com/IridiumIO/CompactGUI) pour Windows.

> Projet communautaire non officiel, sans lien avec CompactGUI ni IridiumIO.

> **Nécessite un disque Btrfs** (par défaut sur Fedora, openSUSE, CachyOS, Garuda…). ext4, XFS et NTFS n'ont pas de compression transparente.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Dossier">
  <img src="docs/screenshot-steam.png" width="32%" alt="Bibliothèque Steam">
  <img src="docs/screenshot-watched.png" width="32%" alt="Dossiers surveillés">
</p>

## Fonctionnalités

- **Sans droits d'administrateur :** le contenu et les dates de modification ne changent pas
- **Estimation préalable** de la taille pour les quatre modes (LZO, ZSTD 3, 9 et 15) ; ZSTD 9 et 15 nécessitent Linux 6.15 ou plus récent
- **Bibliothèque Steam** (native, Flatpak et Snap) avec le gain possible de chaque jeu
- **Dossiers surveillés :** les mises à jour sont recompressées en votre absence ou selon un horaire
- **Fichiers partagés avec des instantanés** détectés et ignorés, car les compresser prendrait plus de place
- **Fichiers identiques stockés une seule fois**, après comparaison octet par octet par le noyau
- **Mai** (« Made with ai ») : méthode propre à l'application, qui teste chaque bloc de 128 Kio et partage les blocs répétés entre fichiers ; Linux 6.15 ou plus récent
- **9 langues d'interface** et paquets `.deb`, `.rpm` et `AppImage`

## Installation

Téléchargez les paquets depuis la page [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest).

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

**Depuis les sources**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

L'AppImage contient sa propre version de GTK et fonctionne aussi sur les distributions plus anciennes.

## Utilisation

1. Choisissez un dossier, déposez-le dans la fenêtre ou ouvrez **Bibliothèque Steam**.
2. Comparez les modes, puis cliquez sur **Compresser**.
3. **Décompresser** rétablit l'état d'origine.

## Développeur

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## Licence

GPL-3.0, voir [`LICENSE`](LICENSE). L'idée et les résultats de la communauté viennent de [CompactGUI](https://github.com/IridiumIO/CompactGUI).
