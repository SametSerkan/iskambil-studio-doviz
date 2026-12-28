"""Tek pencere: uygulama zaten açıksa ikinci kopya açılmaz, açık olan öne getirilir."""
import hashlib
import os

from PySide6.QtNetwork import QLocalServer, QLocalSocket

from iskambil.sabitler import DATA_DIR


def _ad():
    # Aynı veri klasörünü kullanan kopyalar tek pencere sayılır
    yol = os.path.normcase(os.path.abspath(DATA_DIR)).encode("utf-8")
    return "IskambilStudio-" + hashlib.sha1(yol).hexdigest()[:16]


def acik_olani_goster(goster=True):
    """Çalışan bir kopya varsa ona haber verir ve True döner."""
    s = QLocalSocket()
    s.connectToServer(_ad())
    if not s.waitForConnected(500):
        return False
    if os.name == "nt":          # arka plandaki pencerenin öne gelmesine izin ver
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    s.write(b"goster" if goster else b"sessiz")
    s.waitForBytesWritten(1000)
    s.disconnectFromServer()
    return True


def dinle(geri_cagir):
    """Sonraki açılışları dinler; "goster" gelince geri_cagir() çalışır."""
    QLocalServer.removeServer(_ad())        # çöken bir kopyadan kalan kayıt
    sunucu = QLocalServer()

    def baglandi():
        s = sunucu.nextPendingConnection()
        if s is None:
            return

        def oku():
            if bytes(s.readAll()) == b"goster":
                geri_cagir()
        s.readyRead.connect(oku)
        s.disconnected.connect(s.deleteLater)
        if s.bytesAvailable():
            oku()

    sunucu.newConnection.connect(baglandi)
    sunucu.listen(_ad())
    return sunucu