@echo off
chcp 65001 >nul
title İSKAMBİL Studio - exe oluşturuluyor
cd /d "%~dp0"
echo Gerekli paketler yükleniyor...
python -m pip install --upgrade -r requirements.txt pyinstaller || goto hata
echo.
echo Exe oluşturuluyor (birkaç dakika sürebilir)...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name IskambilStudio --icon assets\iskambil.ico ^
  --exclude-module tkinter.test iskambil_studio.pyw || goto hata
echo.
echo Bitti! Dosya: %cd%\dist\IskambilStudio.exe
explorer dist
pause
exit /b 0
:hata
echo.
echo Bir hata oluştu. Yukarıdaki mesajı kontrol edin.
pause
exit /b 1
