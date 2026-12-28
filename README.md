<p align="center"><img src="assets/logo.png" width="96" alt="İSKAMBİL Studio logosu"></p>

<h1 align="center">İSKAMBİL Studio</h1>

<p align="center">Döviz · Altın · Borsa · Kripto · Grafik · Portföy · Mevduat<br>
Windows için açık kaynaklı, Türkçe masaüstü piyasa takip uygulaması</p>

![Özet ekranı](assets/ekran_ozet.png)

## Neler yapabilir?

| Bölüm | Ne var? | Veri kaynağı |
|---|---|---|
| **Özet** | Kartlar: ekleyin, kaldırın, sürükleyip sıralayın, sağ tıkla kaynak seçin | Aşağıdakiler |
| **Döviz** | 11 para birimi, birim fiyat ve tutar çevirme | TCMB · Avrupa Merkez Bankası · eklediğiniz kaynak |
| **Altın** | Gram, çeyrek, yarım, tam, ata, ons; miktar çevirme | **Eklediğiniz kaynak** |
| **Borsa** | Hisse fiyatları, arama, sıralama | **Eklediğiniz kaynak** |
| **Kripto** | BtcTurk'teki tüm TL çiftleri, ₺ ve $ fiyatı | BtcTurk |
| **Grafik** | Döviz ve kriptonun 1 ay – 5 yıl geçmişi | Avrupa Merkez Bankası · BtcTurk |
| **Portföy** | Alım ve satışlar, kâr / zarar, dağılım ve değer geçmişi, Excel'e aktarma, yedekleme | Yukarıdakiler |
| **Birikim** | TL, döviz, altın, hisse ya da kripto hedefleri (Portföy'ün içinde) | Yukarıdakiler |
| **Mevduat** | Mevduat getirisi: brüt faiz, stopaj, net kazanç | Hesaplayıcı (oranı siz yazarsınız) |
| **Alarmlar** | “Dolar 52'nin üstüne çıkınca”, “BTC 2 milyonun altına inince” → Windows bildirimi (Portföy'ün içinde) | Yukarıdakiler |
| **Favoriler** | Takip ettiğiniz varlıklar kart olarak | — |

Ayrıca:

- **Sistem tepsisi:** pencereyi kapatınca uygulama saatin yanındaki simgede çalışmaya devam eder; üzerine gelince dolar, euro, altın ve BTC görünür, alarmlar çalmaya devam eder
- **Üç tema:** koyu, açık ve gece mavisi
- **İnternet yokken son fiyatlar:** bağlantı koptuğunda en son kaydedilen fiyatlar, kaydedildiği saatle gösterilir
- **Ayarlar:** açılış sayfası, otomatik yenileme sıklığı, Windows ile (isterseniz yalnız tepside) başlatma
- **Hata bildir / öneri gönder:** Ayarlar → Yardım; GitHub'da hazır doldurulmuş bir bildirim açar
- **Tek tıkla güncelleme:** yeni sürüm çıkınca “Şimdi güncelle” ile uygulama yeni sürümü indirir, doğrular (SHA-256) ve kendini yeniler
- **İlk açılış tanıtımı** ve kaynak doğrulama

## Veri kaynakları hakkında

Uygulama **yerleşik olarak yalnızca resmi ya da açık API'leri** kullanır:

- [TCMB gösterge kurları](https://www.tcmb.gov.tr/kurlar/today.xml)
- [Frankfurter](https://frankfurter.dev) — Avrupa Merkez Bankası referans kurları
- [BtcTurk herkese açık API](https://docs.btcturk.com)
- [Binance herkese açık piyasa verisi](https://developers.binance.com) — Özet'te Bitcoin ve Ethereum için isteğe bağlı ikinci kaynak

Altın ve hisse fiyatları için Türkiye'de herkese açık, ücretsiz ve resmi bir API bulunmadığından bu bölümler **kendi eklediğiniz kaynakla** çalışır:

### 1. Linkten kaynak ekleme

**Ayarlar → Kaynaklar → Linkten kaynak ekle**. Fiyatların tablo halinde durduğu bir sayfanın linkini yapıştırın; uygulama sayfadaki tabloları bulur, siz bir kez *ad / alış / satış* sütunlarını seçersiniz.

![Linkten kaynak ekleme](assets/ekran_link_ekle.png)

> Fiyatları sonradan JavaScript ile yükleyen sayfalarda tablo bulunamayabilir; bunlar için eklenti yazabilirsiniz.

### 2. Eklenti

**Ayarlar → Kaynaklar → Eklenti klasörünü aç** ile açılan klasöre bir `.py` dosyası koyun. Örnek: [`kaynaklar/ornek_kaynak.py.ornek`](kaynaklar/ornek_kaynak.py.ornek)

```python
AD = "Benim altın kaynağım"
TUR = "altin"            # "doviz", "altin" ya da "borsa"

def cek():
    # ... veriyi al ...
    return {"gram": (5400.0, 5450.0), "ceyrek": (8900.0, 9020.0)}
```

| TUR | `cek()` dönüşü |
|---|---|
| `doviz` | `{"USD": (alış, satış), "EUR": (alış, satış), ...}` — 1 birim kaç ₺ |
| `altin` | `{"gram": (alış, satış), "ceyrek": ..., "yarim": ..., "tam": ..., "ata": ..., "ons": ...}` |
| `borsa` | `[{"kod": "ABC", "son": 12.5, "degisim": -1.2, "dusuk": ..., "yuksek": ..., "kapanis": ...}]` |

Borsa eklentilerinde fiyatlar dolar ise `PARA = "USD"` ekleyin.

> ⚠️ Eklentiler bilgisayarınızda Python kodu olarak çalışır; yalnızca güvendiğiniz eklentileri kullanın.
> Link ya da eklenti ile eklediğiniz bir sitenin verisini kullanırken **o sitenin kullanım koşullarına uymak sizin sorumluluğunuzdadır.** Mümkünse sitenin resmi API'sini tercih edin.

## Kurulum

Python gerekmez. İki seçenek var:

| | İndir | Ne olur? |
|---|---|---|
| **Kurulum programı** (önerilen) | [IskambilStudio-Kurulum.exe](../../releases/latest/download/IskambilStudio-Kurulum.exe) | Başlat menüsüne ve isterseniz masaüstüne kısayol koyar, *Ayarlar → Uygulamalar*'dan kaldırılabilir. Yönetici izni istemez. |
| **Taşınabilir** | [IskambilStudio.exe](../../releases/latest/download/IskambilStudio.exe) | Kurulum yok; tek dosya, istediğiniz klasörde (USB bellekte bile) çalışır. |

İkisi de yeni sürüm çıktığında **“Şimdi güncelle”** ile kendini günceller. Kaldırırken favorileriniz, portföyünüz ve ayarlarınız silinmez.

İmzasız bir program olduğu için Windows ilk açılışta *"Windows bilgisayarınızı korudu"* diyebilir: **Ek bilgi → Yine de çalıştır**.

Neler değişti: [Sürüm notları](CHANGELOG.md)

### Kaynak koddan

Python 3.10+ gerekir.

```bash
pip install -r requirements.txt
python iskambil_studio.pyw
```

Kendiniz exe yapmak için Windows'ta `exe_yap.bat` dosyasına çift tıklayın; sonuç `dist\IskambilStudio.exe` olur.

## Geliştiriciler için

```
iskambil_studio.pyw      başlatıcı
iskambil/
├── sabitler.py          sürüm, dosya yolları, sabit veriler
├── yardimci.py          sayı / tarih okuma ve biçimlendirme
├── veri/                internetten veri ve hesaplar (arayüzsüz)
│   ├── doviz.py  kripto.py  gecmis.py  faiz.py  alarm.py
│   ├── kaynaklar.py     linkten eklenen tablolar ve eklentiler
│   ├── dogrulama.py     Kaynaklar sayfasındaki kontroller
│   └── guncelleme.py    GitHub'dan sürüm kontrolü ve kendini güncelleme
├── arayuz/              tema, simgeler, ortak bileşenler
├── sayfalar/            her sayfa ayrı dosyada (ozet.py, doviz.py, alarmlar.py …)
├── pencere.py           ana pencere: sayfaları birleştirir
├── tepsi.py             sistem tepsisi
└── sistem.py            Windows'a özgü işler
testler/                 pytest testleri
```

Testleri çalıştırmak için: `pip install pytest` ve depo kökünde `python -m pytest testler`. Testler her yüklemede GitHub Actions'ta da çalışır; exe derlenmeden önce de çalışır ve geçmezse sürüm yayınlanmaz.

Depoyu kendi hesabınıza kopyaladıysanız `iskambil/sabitler.py` içindeki `GITHUB_REPO` satırına `"kullaniciadi/depo-adi"` yazın; güncelleme kontrolü o deponun *Releases* sayfasını kullanır. `v1.4.0` gibi bir etiket gönderdiğinizde GitHub Actions exe'yi derleyip sürüm sayfasına ekler.

Arayüzü internetsiz, sahte verilerle denemek için: `ISKAMBIL_DEMO=1` ortam değişkeniyle çalıştırın.

## Gizlilik

- Uygulama hesap, kayıt ya da kişisel bilgi istemez; **hiçbir kullanıcı verisini dışarı göndermez.**
- İnternete yalnızca fiyatları okumak için yukarıdaki kaynaklara, sizin eklediğiniz adreslere ve (açıksa) yeni sürüm kontrolü için GitHub'a bağlanır.
- Favoriler, portföy, eklediğiniz kaynaklar ve ayarlar yalnızca bilgisayarınızda, `%APPDATA%\IskambilStudio` klasöründe tutulur.

## Uyarı

Bu uygulama bilgi amaçlıdır; **yatırım tavsiyesi değildir.** Fiyatlar gecikmeli ya da hatalı olabilir; işlem yapmadan önce resmi kaynaktan kontrol edin.

## Lisans

[MIT](LICENSE)
