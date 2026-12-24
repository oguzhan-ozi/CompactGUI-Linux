# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

原生 GTK4 / libadwaita 应用,利用 Btrfs 的透明压缩缩小游戏、程序和文件夹。文件照常使用。本项目参考 Windows 版 [CompactGUI](https://github.com/IridiumIO/CompactGUI) 的创意,为 Linux 从零编写。

> 非官方社区项目,与 CompactGUI 或 IridiumIO 无关。

> **需要 Btrfs 驱动器**(Fedora、openSUSE、CachyOS、Garuda 等默认使用)。ext4、XFS 和 NTFS 没有透明压缩功能。

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="文件夹">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam 库">
  <img src="docs/screenshot-watched.png" width="32%" alt="监视的文件夹">
</p>

## 功能

- **无需管理员权限:** 文件内容和修改时间保持不变
- **压缩前预估**四种模式(LZO、ZSTD 3、9、15)的大小;ZSTD 9 和 15 需要 Linux 6.15 或更新版本
- **Steam 库**(原生、Flatpak 和 Snap),显示每个游戏可节省的空间
- **监视文件夹:** 在您离开时或按计划重新压缩更新
- **自动跳过与快照共享的文件**,因为压缩它们反而会占用更多空间
- **相同的文件只存储一份**,由内核逐字节比对后共享
- **Mai**(“Made with ai”):本应用自有的方法,逐个测试 128 KiB 数据块,并在文件之间共享重复的数据块;需要 Linux 6.15 或更新版本
- **9 种界面语言**,提供 `.deb`、`.rpm` 和 `AppImage` 软件包

## 安装

从 [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) 页面下载软件包。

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

**从源代码运行**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

AppImage 自带 GTK,也可在较旧的发行版上运行。

## 使用方法

1. 选择文件夹、将其拖入窗口,或打开 **Steam 库**。
2. 比较各模式,然后点击**压缩**。
3. **解除压缩**可恢复原状。

## 开发者

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## 许可证

GPL-3.0,参见 [`LICENSE`](LICENSE)。创意和社区结果来自 [CompactGUI](https://github.com/IridiumIO/CompactGUI)。
