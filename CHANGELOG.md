# Sürüm notları

Her sürümde nelerin değiştiği. İndirmek için: [Releases](https://github.com/SametSerkan/iskambil-studio-doviz/releases)

## 1.4.0

**Yeni**
- 🎯 **Birikim hedefleri** (Portföy → Birikim): TL, döviz, altın, hisse ya da kripto cinsinden birden fazla hedef, Özet'te çubuklu hedef kartları, isteğe bağlı bitiş tarihi ve ulaşınca bildirim.
- **Portföy:** dağılım ve değer geçmişi grafikleri, satış kaydı (gerçekleşen kâr / zarar, satışı geri alma), Excel'e aktarma, yedekleme ve geri yükleme.
- **Özet sizin:** tablolarda sağ tık → *Özete ekle*; kartları sürükleyip sıralayın, sağ tıkla kaldırın ya da kaynağını seçin.
- **Gece mavisi teması** (Ayarlar → Genel).
- Altın kartlarında günlük değişim (uygulama önceki günün fiyatını saklayıp karşılaştırır).
- Bitcoin ve Ethereum kartları için ikinci kaynak: Binance.
- Yerleşik kaynaklar (TCMB, Frankfurter, BtcTurk) silinip geri getirilebiliyor.
- Kurulu alarmlar düzenlenebiliyor; portföyde alarmı olan varlığın yanında zil simgesi.

**Görünüm**
- Yeni iki tonlu simgeler, simgeli sayfa başlıkları, daha belirgin menü, düğme ve yazılar.
- Üst menü sadeleşti: Alarmlar Portföy'ün, Kaynaklar Ayarlar'ın içinde; “Faiz” artık “Mevduat Hesaplama”.

**Düzeltmeler**
- Boşluk içeren klasörlerde düğme, liste ve tablo görünümü yüklenmiyordu.
- Uygulama açıkken yeniden açılınca ikinci kopya başlıyordu.
- Döviz tablosunda aynı anda iki satır seçili görünüyordu.
- Fiyatlar gelmeden portföy toplamı 0 ₺ görünüyordu.

## 1.3.0

**Yeni**
- 🔔 **Fiyat alarmları:** “Dolar 52 ₺'nin üstüne çıkınca”, “BTC 2 milyonun altına inince” gibi alarm kurun; hedef geçilince Windows bildirimi gelir. Tablolarda sağ tık → *Alarm kur…*
- **Sistem tepsisi:** pencereyi kapatınca uygulama saatin yanındaki simgede çalışmaya ve alarmları izlemeye devam eder. Simgenin üzerine gelince dolar, euro, altın ve BTC görünür.
- **Windows ile tepside başlatma** (Ayarlar → Başlangıç).
- **Tek tıkla güncelleme:** yeni sürüm çıkınca “Şimdi güncelle” ile uygulama yeni sürümü indirir, doğrular (SHA-256) ve kendini yeniler.
- **Kurulum programı:** Başlat menüsü ve masaüstü kısayolu, *Program ekle / kaldır*'dan kaldırma. İsteyen yine tek dosyalık (taşınabilir) exe'yi kullanabilir.
- **Hata bildir:** Ayarlar → Yardım; sürüm ve hata kaydı hazır doldurulmuş bir GitHub bildirimi açar.

**İyileştirmeler**
- Windows bildirimlerinde ve Görev Yöneticisi'nde uygulamanın adı görünür.
- Linkten borsa kaynağı eklerken “22 Ayar Gram” gibi satırların hisse sanılması düzeltildi.
- Hata kaydı artık uygulamanın kendi veri klasöründe; 1 MB'ı geçince eski kayıtlar silinir.

**Geliştiriciler için**
- Kod tek dosyadan `iskambil/` paketine (28 dosya) bölündü; 60'a yakın otomatik test eklendi. Testler her yüklemede ve exe derlenmeden önce çalışır.

## 1.1.1

- Görev çubuğunda uygulama logosu görünmüyordu; düzeltildi.

## 1.1.0

İlk yayınlanan sürüm.

- Döviz (TCMB, Avrupa Merkez Bankası), kripto (BtcTurk), portföy, faiz hesaplayıcı
- Altın ve borsa için linkten ya da eklentiyle kendi kaynağını ekleme
- Koyu / açık tema, ayarlar, ilk açılış tanıtımı
- İnternet yokken son kayıtlı fiyatlar, güncelleme bildirimi
