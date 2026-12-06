<p align="center"><img src="assets/logo.png" width="96" alt="İSKAMBİL Studio logosu"></p>

<h1 align="center">İSKAMBİL Studio</h1>

<p align="center">Döviz · Altın · Borsa · Kripto · Grafik · Portföy · Faiz<br>
Windows için açık kaynaklı, Türkçe masaüstü piyasa takip uygulaması</p>

![Özet ekranı](assets/ekran_ozet.png)

## Neler yapabilir?

| Bölüm | Ne var? | Veri kaynağı |
|---|---|---|
| **Özet** | Dolar, Euro, Sterlin, altın, Bitcoin, Ethereum ve portföy kartları | Aşağıdakiler |
| **Döviz** | 11 para birimi, birim fiyat ve tutar çevirme | TCMB · Avrupa Merkez Bankası · eklediğiniz kaynak |
| **Altın** | Gram, çeyrek, yarım, tam, ata, ons; miktar çevirme | **Eklediğiniz kaynak** |
| **Borsa** | Hisse fiyatları, arama, sıralama | **Eklediğiniz kaynak** |
| **Kripto** | BtcTurk'teki tüm TL çiftleri, ₺ ve $ fiyatı | BtcTurk |
| **Grafik** | Döviz ve kriptonun 1 ay – 5 yıl geçmişi | Avrupa Merkez Bankası · BtcTurk |
| **Portföy** | Alımlarınız, ortalama maliyet, kâr / zarar | Yukarıdakiler |
| **Faiz** | Mevduat getirisi: brüt faiz, stopaj, net kazanç | Hesaplayıcı (oranı siz yazarsınız) |
| **Favoriler** | Takip ettiğiniz varlıklar kart olarak | — |

Ayrıca:

- **Koyu ve açık tema**
- **İnternet yokken son fiyatlar:** bağlantı koptuğunda en son kaydedilen fiyatlar, kaydedildiği saatle gösterilir
- **Ayarlar:** açılış sayfası, otomatik yenileme sıklığı, Windows ile başlatma
- **Güncelleme bildirimi:** yeni sürüm yayınlanınca üst şeritte düğme belirir (hiçbir şey kendiliğinden indirilmez)
- **İlk açılış tanıtımı** ve kaynak doğrulama

## Veri kaynakları hakkında

Uygulama **yerleşik olarak yalnızca resmi ya da açık API'leri** kullanır:

- [TCMB gösterge kurları](https://www.tcmb.gov.tr/kurlar/today.xml)
- [Frankfurter](https://frankfurter.dev) — Avrupa Merkez Bankası referans kurları
- [BtcTurk herkese açık API](https://docs.btcturk.com)

Altın ve hisse fiyatları için Türkiye'de herkese açık, ücretsiz ve resmi bir API bulunmadığından bu bölümler **kendi eklediğiniz kaynakla** çalışır:

### 1. Linkten kaynak ekleme

**Kaynaklar → Linkten kaynak ekle**. Fiyatların tablo halinde durduğu bir sayfanın linkini yapıştırın; uygulama sayfadaki tabloları bulur, siz bir kez *ad / alış / satış* sütunlarını seçersiniz.

![Linkten kaynak ekleme](assets/ekran_link_ekle.png)

> Fiyatları sonradan JavaScript ile yükleyen sayfalarda tablo bulunamayabilir; bunlar için eklenti yazabilirsiniz.

### 2. Eklenti

**Kaynaklar → Eklenti klasörünü aç** ile açılan klasöre bir `.py` dosyası koyun. Örnek: [`kaynaklar/ornek_kaynak.py.ornek`](kaynaklar/ornek_kaynak.py.ornek)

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

### Hazır exe (önerilen)

[Releases](../../releases) sayfasından `IskambilStudio.exe` dosyasını indirip çalıştırın. Python gerekmez.

İmzasız bir program olduğu için Windows ilk açılışta *"Windows bilgisayarınızı korudu"* diyebilir: **Ek bilgi → Yine de çalıştır**.

### Kaynak koddan

Python 3.10+ gerekir.

```bash
pip install -r requirements.txt
python iskambil_studio.pyw
```

Kendiniz exe yapmak için Windows'ta `exe_yap.bat` dosyasına çift tıklayın; sonuç `dist\IskambilStudio.exe` olur.

## Geliştiriciler için

Depoyu kendi hesabınıza kopyaladıysanız `iskambil_studio.pyw` dosyasının başındaki `GITHUB_REPO = ""` satırına `"kullaniciadi/depo-adi"` yazın; güncelleme kontrolü o deponun *Releases* sayfasını kullanır. `v1.1.0` gibi bir etiket gönderdiğinizde GitHub Actions exe'yi derleyip sürüm sayfasına ekler.

Arayüzü internetsiz, sahte verilerle denemek için: `ISKAMBIL_DEMO=1` ortam değişkeniyle çalıştırın.

## Gizlilik

- Uygulama hesap, kayıt ya da kişisel bilgi istemez; **hiçbir kullanıcı verisini dışarı göndermez.**
- İnternete yalnızca fiyatları okumak için yukarıdaki kaynaklara, sizin eklediğiniz adreslere ve (açıksa) yeni sürüm kontrolü için GitHub'a bağlanır.
- Favoriler, portföy, eklediğiniz kaynaklar ve ayarlar yalnızca bilgisayarınızda, `%APPDATA%\IskambilStudio` klasöründe tutulur.

## Uyarı

Bu uygulama bilgi amaçlıdır; **yatırım tavsiyesi değildir.** Fiyatlar gecikmeli ya da hatalı olabilir; işlem yapmadan önce resmi kaynaktan kontrol edin.

## Lisans

[MIT](LICENSE)
