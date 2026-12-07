@echo off
chcp 65001 >nul
title İSKAMBİL Studio - exe oluşturuluyor
cd /d "%~dp0"
echo Gerekli paketler yükleniyor...
python -m pip install --upgrade -r requirements.txt pyinstaller || goto hata
echo.
echo Exe oluşturuluyor (birkaç dakika sürebilir)...
python araclar\surum_bilgisi.py || goto hata
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name IskambilStudio --icon assets\iskambil.ico --version-file surum_bilgisi.txt ^
  --exclude-module tkinter.test iskambil_studio.pyw || goto hata
echo.
set ISCC=
for /d %%D in ("%ProgramFiles(x86)%\Inno Setup*" "%ProgramFiles%\Inno Setup*") do if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
if defined ISCC (
  echo Kurulum programı oluşturuluyor...
  for /f %%V in ('python araclar\surum_bilgisi.py --surum') do "%ISCC%" /Q "/DSurum=%%V" kurulum\iskambil.iss || goto hata
  echo Kurulum programı: %cd%\dist\IskambilStudio-Kurulum.exe
) else (
  echo Not: Inno Setup kurulu olmadığı için kurulum programı yapılmadı ^(isteğe bağlı^).
)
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
