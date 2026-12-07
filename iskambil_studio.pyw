"""
İSKAMBİL Studio — Döviz · Altın · Borsa · Kripto · Grafik · Portföy · Faiz
==========================================================================
Açık kaynaklı masaüstü piyasa takip uygulaması (MIT lisansı).

Kurulum:   pip install -r requirements.txt
Çalıştırma: python iskambil_studio.pyw

Kod iskambil/ klasöründedir; bu dosya yalnızca başlatıcıdır.

Yerleşik veri kaynakları yalnızca resmi / açık API'lerdir:
    TCMB gösterge kurları · Frankfurter (Avrupa Merkez Bankası) · BtcTurk
Altın ve borsa için kullanıcı kendi kaynağını ekler (link ya da eklenti).

Veriler %APPDATA% içindeki IskambilStudio klasöründe tutulur.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from iskambil.gunluk import _ensure_packages, _show_fatal  # noqa: E402

try:
    _ensure_packages()
except SystemExit:
    raise
except Exception:
    _show_fatal("İSKAMBİL Studio", traceback.format_exc())
    sys.exit(1)

from iskambil.uygulama import main  # noqa: E402

if __name__ == "__main__":
    main()
