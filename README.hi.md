# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Btrfs के पारदर्शी कंप्रेशन से गेम, प्रोग्राम और फ़ोल्डर छोटे करने वाला नेटिव GTK4 / libadwaita ऐप। फ़ाइलें पहले जैसी ही काम करती हैं। Windows के [CompactGUI](https://github.com/IridiumIO/CompactGUI) के विचार पर Linux के लिए शुरू से लिखा गया।

> अनौपचारिक सामुदायिक प्रोजेक्ट, CompactGUI या IridiumIO से संबंधित नहीं।

> **Btrfs ड्राइव ज़रूरी है** (Fedora, openSUSE, CachyOS, Garuda आदि में डिफ़ॉल्ट)। ext4, XFS और NTFS में पारदर्शी कंप्रेशन नहीं है।

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="फ़ोल्डर">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam लाइब्रेरी">
  <img src="docs/screenshot-watched.png" width="32%" alt="निगरानी वाले फ़ोल्डर">
</p>

## विशेषताएँ

- **एडमिन अनुमति की ज़रूरत नहीं:** फ़ाइल की सामग्री और बदलाव की तारीख़ वही रहती है
- **पहले से अनुमान:** चारों मोड (LZO, ZSTD 3, 9 और 15) का आकार दिखाता है; ZSTD 9 और 15 के लिए Linux 6.15 या नया चाहिए
- **Steam लाइब्रेरी** (नेटिव, Flatpak और Snap): हर गेम की संभावित बचत
- **निगरानी वाले फ़ोल्डर:** अपडेट आपके दूर रहने पर या तय समय पर फिर कंप्रेस होते हैं
- **स्नैपशॉट के साथ साझा फ़ाइलें** पहचानकर छोड़ी जाती हैं, क्योंकि उन्हें कंप्रेस करने से ज़्यादा जगह लगेगी
- **एक जैसी फ़ाइलें एक ही बार रखी जाती हैं**, कर्नेल पहले हर बाइट मिलाता है
- **Mai** (“Made with ai”): ऐप का अपना तरीका, जो हर 128 KiB ब्लॉक जाँचता है और फ़ाइलों के बीच दोहराए गए ब्लॉक साझा करता है; Linux 6.15 या नया चाहिए
- **9 इंटरफ़ेस भाषाएँ** और `.deb`, `.rpm`, `AppImage` पैकेज

## इंस्टॉलेशन

पैकेज [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) पेज से डाउनलोड करें।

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

**सोर्स से चलाएँ**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

AppImage अपना GTK साथ लाता है और पुराने डिस्ट्रीब्यूशन पर भी चलता है।

## इस्तेमाल

1. फ़ोल्डर चुनें, विंडो पर छोड़ें या **Steam लाइब्रेरी** खोलें।
2. मोड की तुलना करें और **कंप्रेस करें** दबाएँ।
3. **कंप्रेशन हटाएँ** से सब पहले जैसा हो जाता है।

## डेवलपर

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## लाइसेंस

GPL-3.0, [`LICENSE`](LICENSE) देखें। विचार और सामुदायिक नतीजे [CompactGUI](https://github.com/IridiumIO/CompactGUI) से हैं।
