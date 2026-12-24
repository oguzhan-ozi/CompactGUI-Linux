# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Native GTK4-/libadwaita-Anwendung, die Spiele, Programme und Ordner mit der transparenten Komprimierung von Btrfs verkleinert. Dateien funktionieren genau wie vorher. Für Linux von Grund auf neu geschrieben, nach der Idee von [CompactGUI](https://github.com/IridiumIO/CompactGUI) für Windows.

> Inoffizielles Community-Projekt ohne Verbindung zu CompactGUI oder IridiumIO.

> **Benötigt ein Btrfs-Laufwerk** (Standard bei Fedora, openSUSE, CachyOS, Garuda …). ext4, XFS und NTFS haben keine transparente Komprimierung.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Ordner">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam-Bibliothek">
  <img src="docs/screenshot-watched.png" width="32%" alt="Überwachte Ordner">
</p>

## Funktionen

- **Ohne Administratorrechte:** Inhalt und Änderungsdatum bleiben gleich
- **Schätzung vorab** für alle vier Modi (LZO, ZSTD 3, 9 und 15); ZSTD 9 und 15 benötigen Linux 6.15 oder neuer
- **Steam-Bibliothek** (nativ, Flatpak und Snap) mit der möglichen Ersparnis jedes Spiels
- **Überwachte Ordner:** Updates werden in deiner Abwesenheit oder nach Zeitplan erneut komprimiert
- **Mit Schnappschüssen geteilte Dateien** werden erkannt und übersprungen, weil sie komprimiert mehr Platz bräuchten
- **Identische Dateien nur einmal gespeichert**, nach Byte-für-Byte-Vergleich durch den Kernel
- **Mai** („Made with ai“): eigene Methode, die jeden 128-KiB-Block testet und wiederholte Blöcke zwischen Dateien teilt; Linux 6.15 oder neuer
- **9 Oberflächensprachen** sowie `.deb`-, `.rpm`- und `AppImage`-Pakete

## Installation

Lade die Pakete von der Seite [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) herunter.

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

**Aus dem Quellcode**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

Das AppImage bringt sein eigenes GTK mit und läuft auch auf älteren Distributionen.

## Verwendung

1. Wähle einen Ordner, ziehe ihn ins Fenster oder öffne die **Steam-Bibliothek**.
2. Vergleiche die Modi und klicke auf **Komprimieren**.
3. **Dekomprimieren** macht alles rückgängig.

## Entwickler

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## Lizenz

GPL-3.0, siehe [`LICENSE`](LICENSE). Idee und Community-Ergebnisse stammen von [CompactGUI](https://github.com/IridiumIO/CompactGUI).
