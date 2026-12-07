"""Exe'nin içine gömülecek Windows sürüm bilgisini (ürün adı, sürüm, telif) üretir.
Windows bildirimlerin başlığında ve Görev Yöneticisi'nde bu adı gösterir.

Kullanım (depo kökünde):  python araclar/surum_bilgisi.py  → surum_bilgisi.txt
Sonra:  pyinstaller ... --version-file surum_bilgisi.txt
Yalnız sürüm numarası için:  python araclar/surum_bilgisi.py --surum
"""
import os
import re
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sab = open(os.path.join(KOK, "iskambil", "sabitler.py"), encoding="utf-8").read()
ver = re.search(r'^VERSION\s*=\s*"([^"]+)"', sab, re.M).group(1)
brand = re.search(r'^BRAND\s*=\s*"([^"]+)"', sab, re.M).group(1)
if "--surum" in sys.argv:
    print(ver)
    sys.exit(0)
nums = (tuple(int(x) for x in re.findall(r"\d+", ver)[:3]) + (0, 0, 0))[:3] + (0,)

METIN = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041F04B0', [
      StringStruct('CompanyName', {brand!r}),
      StringStruct('FileDescription', {brand!r}),
      StringStruct('FileVersion', {ver!r}),
      StringStruct('InternalName', 'IskambilStudio'),
      StringStruct('LegalCopyright', 'MIT lisansı'),
      StringStruct('OriginalFilename', 'IskambilStudio.exe'),
      StringStruct('ProductName', {brand!r}),
      StringStruct('ProductVersion', {ver!r})])]),
    VarFileInfo([VarStruct('Translation', [1055, 1200])])
  ]
)
"""
with open(os.path.join(KOK, "surum_bilgisi.txt"), "w", encoding="utf-8") as f:
    f.write(METIN)
print(f"surum_bilgisi.txt yazıldı: {brand} {ver}")
