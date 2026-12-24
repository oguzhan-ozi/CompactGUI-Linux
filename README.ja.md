# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Btrfs の透過圧縮でゲーム、プログラム、フォルダーを小さくするネイティブ GTK4 / libadwaita アプリです。ファイルはこれまでどおり使えます。Windows 版 [CompactGUI](https://github.com/IridiumIO/CompactGUI) のアイデアをもとに、Linux 向けにゼロから書きました。

> 非公式のコミュニティプロジェクトです。CompactGUI や IridiumIO とは関係ありません。

> **Btrfs ドライブが必要です**(Fedora、openSUSE、CachyOS、Garuda などの既定)。ext4、XFS、NTFS には透過圧縮がありません。

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="フォルダー">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam ライブラリ">
  <img src="docs/screenshot-watched.png" width="32%" alt="監視中のフォルダー">
</p>

## 機能

- **管理者権限は不要:** ファイルの内容と更新日時は変わりません
- **圧縮前に見積もり:** 4 つのモード (LZO、ZSTD 3、9、15) のサイズを表示。ZSTD 9 と 15 には Linux 6.15 以降が必要です
- **Steam ライブラリ** (ネイティブ、Flatpak、Snap): ゲームごとに節約できる容量を表示
- **フォルダーの監視:** 離席中またはスケジュールで更新分を再圧縮
- **スナップショットと共有しているファイル**は、圧縮するとかえって容量が増えるため検出してスキップ
- **同一のファイルは 1 つだけ保存:** カーネルがバイト単位で比較してから共有します
- **Mai** (「Made with ai」): 128 KiB のブロックごとに試し、ファイル間で重複するブロックを共有する独自の方式。Linux 6.15 以降が必要です
- **9 つの表示言語**と `.deb`、`.rpm`、`AppImage` パッケージ

## インストール

[Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) ページからパッケージをダウンロードしてください。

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

**ソースから実行**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

AppImage は GTK を同梱しており、古いディストリビューションでも動作します。

## 使い方

1. フォルダーを選択するか、ウィンドウにドロップするか、**Steam ライブラリ**を開きます。
2. モードを比較して**圧縮**をクリックします。
3. **圧縮を解除**で元に戻せます。

## 開発者

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## ライセンス

GPL-3.0。[`LICENSE`](LICENSE) を参照してください。アイデアとコミュニティの結果は [CompactGUI](https://github.com/IridiumIO/CompactGUI) によるものです。
