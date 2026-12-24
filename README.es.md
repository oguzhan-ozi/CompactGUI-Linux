# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Aplicación nativa GTK4 / libadwaita que reduce juegos, programas y carpetas con la compresión transparente de Btrfs. Los archivos funcionan igual que antes. Escrita desde cero para Linux a partir de la idea de [CompactGUI](https://github.com/IridiumIO/CompactGUI) para Windows.

> Proyecto comunitario no oficial, sin relación con CompactGUI ni IridiumIO.

> **Requiere una unidad Btrfs** (predeterminado en Fedora, openSUSE, CachyOS, Garuda…). ext4, XFS y NTFS no tienen compresión transparente.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Carpeta">
  <img src="docs/screenshot-steam.png" width="32%" alt="Biblioteca de Steam">
  <img src="docs/screenshot-watched.png" width="32%" alt="Carpetas vigiladas">
</p>

## Características

- **Sin permisos de administrador:** el contenido y las fechas de modificación no cambian
- **Estimación previa** del tamaño con los cuatro modos (LZO, ZSTD 3, 9 y 15); ZSTD 9 y 15 requieren Linux 6.15 o posterior
- **Biblioteca de Steam** (nativa, Flatpak y Snap) con el ahorro posible de cada juego
- **Carpetas vigiladas:** las actualizaciones se comprimen de nuevo cuando no estás o según un horario
- **Archivos compartidos con instantáneas** detectados y omitidos, porque comprimirlos ocuparía más espacio
- **Archivos idénticos guardados una sola vez**, tras compararlos byte a byte en el kernel
- **Mai** («Made with ai»): método propio que prueba cada bloque de 128 KiB y comparte los bloques repetidos entre archivos; Linux 6.15 o posterior
- **9 idiomas de interfaz** y paquetes `.deb`, `.rpm` y `AppImage`

## Instalación

Descarga los paquetes desde la página [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest).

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

**Desde el código fuente**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

La AppImage incluye su propio GTK y también funciona en distribuciones antiguas.

## Uso

1. Elige una carpeta, suéltala en la ventana o abre **Biblioteca de Steam**.
2. Compara los modos y pulsa **Comprimir**.
3. **Descomprimir** devuelve todo a su estado original.

## Desarrollador

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## Licencia

GPL-3.0, consulta [`LICENSE`](LICENSE). La idea y los resultados de la comunidad proceden de [CompactGUI](https://github.com/IridiumIO/CompactGUI).
