# CompactGUI Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Oyunları, programları ve klasörleri Btrfs'in saydam sıkıştırmasıyla küçülten yerel GTK4 / libadwaita uygulaması. Dosyalar eskisi gibi çalışır, yalnızca daha az yer kaplar. **CompactGUI Linux**, Windows'taki [CompactGUI](https://github.com/IridiumIO/CompactGUI) fikrinden yola çıkılarak Linux için sıfırdan yazıldı.

> Resmi olmayan topluluk projesidir; CompactGUI veya IridiumIO ile bağlantılı değildir.

> **Btrfs sürücü gerekir.** Fedora, openSUSE, CachyOS, Garuda ve başkaları varsayılan olarak Btrfs kullanır. ext4 (Ubuntu, Debian ve Mint'in varsayılanı), XFS ve NTFS'te saydam sıkıştırma yoktur; uygulama bu sistemlerde açılır ama bu sürücülerdeki klasörleri sıkıştıramaz.

<p align="center">
  <img src="docs/screenshot-folder.png" width="32%" alt="Her mod için tahminlerle klasör">
  <img src="docs/screenshot-steam.png" width="32%" alt="Steam Kütüphanesi">
  <img src="docs/screenshot-watched.png" width="32%" alt="İzlenen klasörler">
</p>

## Özellikler

- **Yönetici izni gerekmez:** Size ait dosyalarda çekirdeğin kendi Btrfs arayüzünü kullanır. İçerik ve değiştirilme tarihi aynı kalır.
- **Sıkıştırmadan önce sonucu görün:** Klasörden örnekler alır, her mod için beklenen boyutu ve en uygun modu gösterir.
- **Steam Kütüphanesi:** Yerel, Flatpak ve Snap Steam oyunlarını bulur, her birinin ne kadar kazandıracağını gösterir ve tek tıkla sıkıştırır.
- **İzlenen klasörler:** Oyun güncellemelerini siz uzaktayken veya belirlediğiniz saatte yeniden sıkıştırır. Yeni dosyalar yazılırken de sıkıştırılabilir.
- **Anlık görüntüleri tanır:** Anlık görüntü veya reflink kopyalarıyla paylaşılan dosyaları sıkıştırmak *daha fazla* yer kaplar; bu dosyalar bulunur ve atlanır.
- **Aynı dosyalar bir kez saklanır:** Klasördeki kopyalar diskte tek yer kaplar. Çekirdek önce bayt bayt karşılaştırır, dosyalar yine birbirinden bağımsız değişir.
- **Salt okunur dosyalar da:** Oyunların ve Wine'ın yazmaya karşı koruduğu dosyalar sıkıştırılır, korumaları aynı kalır.
- **Akıllı atlama:** Video, müzik ve arşivleri, ayrıca denemede küçülmeyen dosya türlerini atlar. Klasör bazında kendi tür, ad ve yollarınızı ekleyebilirsiniz.
- **İlerlemeli kuyruk:** Duraklatma, sürdürme, iptal, kalan süre, işlenen dosya ve değiştirilemeyen dosyaların listesi.
- **Topluluk sonuçları:** Windows'taki CompactGUI kullanıcılarının bildirdiği 15.000'den fazla oyun için aranabilir tablo.
- **9 arayüz dili:** Türkçe, İngilizce, Fransızca, İspanyolca, Portekizce, Almanca, Çince, Japonca ve Hintçe (sistemi izler veya Tercihler'den seçilir).
- **Masaüstü entegrasyonu:** Dosya yöneticisi girdisi, oturum açılışında başlatma, bildirimler, koyu ve açık tema, `.deb`, `.rpm` ve `AppImage` paketleri.

## Sıkıştırma modları

| Mod | Kimler için | Not |
| :--- | :--- | :--- |
| LZO | Çok yavaş işlemciler | En az kazanç |
| ZSTD 3 | Hızlı sonuç | İyi kazanç, desteklenen her çekirdekte çalışır |
| ZSTD 9 | Çoğu klasör (varsayılan) | Linux 6.15 veya üstü gerekir |
| ZSTD 15 | Uzun süre duracak büyük oyunlar | Sıkıştırması en uzun süren mod, Linux 6.15 veya üstü gerekir |
| **Mai** | En küçük sonuç | Made with ai. Linux 6.15 veya üstü gerekir |

Tüm ZSTD modları yaklaşık aynı hızda okunur. Yüksek mod yalnızca sıkıştırma sırasında daha uzun sürer.

### Mai

Mai bu uygulamanın kendi yöntemidir, yapay zekâ ile yazıldı. Çekirdek yalnızca bildiği biçimleri okuyabildiği için Mai veriyi normal Btrfs ZSTD olarak saklar. Yeni olan, nasıl karar verdiğidir:

- Dosya adına güvenmek yerine dosyanın her 128 KiB'lık parçasını dener, bu yüzden atlama listesine gerek duymaz.
- Küçülmeyecek dosyaları hiç yazmaz.
- *Farklı* dosyalarda tekrar eden parçaları bulup bir kez saklar. Çekirdek önce bayt bayt karşılaştırır.

| Gerçek klasörün kopyası | ZSTD 15 | Mai |
| :--- | ---: | ---: |
| Epic Games, 1762 MB | 635 MB, 46 sn | 623 MB, 34 sn |
| Program verisi, 675 MB | 277 MB, 17 sn | 269 MB, 14 sn |

İkisinde de aynı dosyalar bir kez saklandı. Tekrarı olmayan klasörlerde sonuç ZSTD 15 ile yaklaşık aynıdır. Uygulamadaki tahmin tekrarları içermez, bu yüzden sonuç çoğu zaman biraz daha küçük çıkar.

## Kurulum

Paketleri [Releases](https://github.com/oguzhan-ozi/CompactGUI-Linux/releases/latest) sayfasından indirin.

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

**Kaynaktan çalıştırma**

```bash
git clone https://github.com/oguzhan-ozi/CompactGUI-Linux
cd CompactGUI-Linux
make
./compactgui-linux
```

AppImage kendi GTK'sini taşır ve eski dağıtımlarda da çalışır. Kaynaktan çalıştırmak için: Python ≥ 3.10, PyGObject, GTK ≥ 4.12, libadwaita ≥ 1.5, `libzstd` ve `gettext`.

## Kullanım

1. Bir klasör seçin, pencereye sürükleyin veya **Steam Kütüphanesi**'ni açın.
2. Modları karşılaştırın, seçenekleri ayarlayın ve **Sıkıştır**'a tıklayın. Bu sırada dosyaları kullanmaya devam edebilirsiniz.
3. Güncellemelerin sonradan yeniden sıkıştırılması için **Bu klasörü izle**'yi açın. **Sıkıştırmayı Kaldır** her şeyi eski haline getirir.

Aynı motor uçbirimde de çalışır:

```bash
compactgui-linux analyse ~/Games/Oyunum
```

```bash
compactgui-linux compress ~/Games/Oyunum --mode zstd:15
```

> Gösterilen boyutlar örneklerden çıkarılan tahminlerdir, çünkü Btrfs kesin sayıları yalnızca yöneticiye gösterir. Kesin değer için `sudo compsize KLASÖR` kullanın.

> Dosya yöneticileri ve `du` özgün boyutu göstermeye devam eder, çünkü programlar dosyaları tam haliyle görür. Artan şey sürücünün boş alanıdır.

## Nasıl çalışır

Uygulama, Btrfs'ten her dosyayı seçilen algoritmayla yeniden yazmasını ister (`BTRFS_IOC_DEFRAG_RANGE`). Btrfs önce sıkıştırılmış kopyayı yazar, eskisini ancak ondan sonra bırakır; işlem yarıda kesilse bile dosyalar sağlam kalır. Tahmin için klasöre yayılmış en fazla 400 adet 128 KiB'lık blok, çekirdeğin yaptığı biçimde bellekte sıkıştırılır.

## Geliştirici

**Oğuzhan Arslan** · [github.com/oguzhan-ozi](https://github.com/oguzhan-ozi)

## Lisans

GPL-3.0, [`LICENSE`](LICENSE) dosyasına bakın. Fikir ve topluluk sonuçları IridiumIO'nun [CompactGUI](https://github.com/IridiumIO/CompactGUI) projesinden gelir.
