# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Native GTK4 / libadwaita app that makes games, programs and folders smaller with the transparent compression of Btrfs. Files keep working exactly as before, they just take up less space. **CompactGUI Linux** is written from scratch for Linux and follows the idea of [CompactGUI](https://github.com/IridiumIO/CompactGUI) for Windows.

> Unofficial community project, not affiliated with CompactGUI or IridiumIO.

> **Needs a Btrfs drive.** Fedora, openSUSE, CachyOS, Garuda and others use Btrfs by default. ext4 (the default of Ubuntu, Debian and Mint), XFS and NTFS have no transparent compression, so the app can start there but cannot compress folders on them.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Folder with estimates for every mode">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam Library">
  <img src="docs/screenshot-watched.png" width="32%" alt="Watched folders">
</p>

## Features

- **No administrator rights:** uses the kernel's own Btrfs interface on files you own. Contents and modification times stay the same.
- **Know before you compress:** samples the folder and shows the expected size for every mode, plus the one that fits best.
- **Steam Library:** finds games of native, Flatpak and Snap Steam, shows what each one can save and compresses them with one click.
- **Watched folders:** compresses game updates again while you are away or on a schedule. New files can also be compressed as they are written.
- **Snapshot aware:** compressing files shared with snapshots or reflink copies would use *more* space, so they are detected and skipped.
- **Identical files stored once:** copies inside a folder share one place on the drive. The kernel compares them byte by byte first, and each file still changes on its own.
- **Read-only files too:** files that games and Wine keep write-protected are compressed and stay protected.
- **Smart skipping:** leaves out videos, music and archives, and any file type that does not shrink in tests. Add your own types, names and paths per folder.
- **Queue with progress:** pause, resume, cancel, time left, current file and a list of files that could not be changed.
- **Community results:** searchable table of more than 15,000 games reported by CompactGUI users on Windows.
- **9 interface languages:** English, Turkish, French, Spanish, Portuguese, German, Chinese, Japanese and Hindi (follows the system or selectable in Preferences).
- **Desktop integration:** file manager entry, start at login, notifications, dark and light themes, and `.deb`, `.rpm` and `AppImage` packages.

## Compression modes

| Mode | Best for | Notes |
| :--- | :--- | :--- |
| LZO | Very slow processors | Smallest savings |
| ZSTD 3 | Quick results | Good savings, works on every supported kernel |
| ZSTD 9 | Most folders (default) | Needs Linux 6.15 or newer |
| ZSTD 15 | Large games you keep | Takes longest to compress, needs Linux 6.15 or newer |
| **Mai** | The smallest result | Made with ai. Needs Linux 6.15 or newer |

All ZSTD modes read back at about the same speed. A higher mode only takes longer while compressing.

### Mai

Mai is this app's own method, made with ai. The kernel can only read formats it knows, so Mai stores plain Btrfs ZSTD data. What is new is how it decides:

- It tests every 128 KiB piece of a file instead of trusting the file name, so skip lists are not needed.
- Files that would not get smaller are not written at all.
- It finds pieces that repeat across *different* files and stores them once. The kernel compares them byte by byte first.

| Copy of a real folder | ZSTD 15 | Mai |
| :--- | ---: | ---: |
| Epic Games, 1762 MB | 635 MB in 46 s | 623 MB in 34 s |
| Program data, 675 MB | 277 MB in 17 s | 269 MB in 14 s |

Both with identical files stored once. Folders without repeats end up about as large as with ZSTD 15. The estimate in the app leaves repeats out, so the result is often a little smaller.

## Installation

Download the packages from the [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) page.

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

**Build from source**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

The AppImage brings its own GTK and runs on older distributions too. Dependencies when running from source: Python ≥ 3.10, PyGObject, GTK ≥ 4.12, libadwaita ≥ 1.5, `libzstd` and `gettext`.

## Usage

1. Choose a folder, drop one on the window, or open **Steam Library**.
2. Compare the modes, adjust the options and click **Compress**. You can keep using the files.
3. Turn on **Watch this folder** to have updates compressed again later. **Uncompress** brings everything back.

The same engine works in a terminal, for example over SSH:

```bash
compactgui-linux analyse ~/Games/MyGame
```

```bash
compactgui-linux compress ~/Games/MyGame --mode zstd:15
```

> The sizes shown are estimates from samples, because Btrfs reveals exact numbers only to the administrator. `sudo compsize FOLDER` prints the exact ones.

> File managers and `du` keep showing the original size, because programs still see the full files. The free space of the drive is what grows.

## How it works

The app asks Btrfs to rewrite each file with the chosen algorithm (`BTRFS_IOC_DEFRAG_RANGE`). Btrfs writes the compressed copy first and only then releases the old one, so an interruption leaves every file intact. For the estimate, up to 400 blocks of 128 KiB spread over the folder are compressed in memory the way the kernel does it.

## Developer

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## License

GPL-3.0, see the [`LICENSE`](LICENSE) file. The idea and the community results come from [CompactGUI](https://github.com/IridiumIO/CompactGUI) by IridiumIO.
