; İSKAMBİL Studio kurulum programı (Inno Setup 6)
; GitHub Actions bunu her sürümde kendisi derler. Elle derlemek için (Windows):
;   python araclar\surum_bilgisi.py --surum            → sürüm numarası
;   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DSurum=1.3.0 kurulum\iskambil.iss
; Önce dist\IskambilStudio.exe oluşturulmuş olmalı (exe_yap.bat).

#ifndef Surum
  #define Surum "0.0.0"
#endif
#define Ad "İSKAMBİL Studio"
#define Exe "IskambilStudio.exe"
#define Depo "https://github.com/SametSerkan/iskambil-studio-doviz"

[Setup]
AppId={{8DB23E76-E328-4D67-A5D1-A5344D503EC1}
AppName={#Ad}
AppVersion={#Surum}
AppVerName={#Ad} {#Surum}
AppPublisher={#Ad}
AppPublisherURL={#Depo}
AppSupportURL={#Depo}/issues
AppUpdatesURL={#Depo}/releases
VersionInfoVersion={#Surum}
VersionInfoProductName={#Ad}
VersionInfoDescription={#Ad} kurulum programı
; Yönetici izni gerekmez: kullanıcının kendi klasörüne kurulur (otomatik güncelleme de
; bu yüzden izin sormadan çalışabilir).
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\IskambilStudio
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=..\dist
OutputBaseFilename=IskambilStudio-Kurulum
SetupIconFile=..\assets\iskambil.ico
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Ad}
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Kurulum sırasında açık olan uygulamayı kapatır (tepside gizli olsa bile)
CloseApplications=force
RestartApplications=no

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#Exe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#Ad}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#Ad}"; Filename: "{app}\{#Exe}"; Tasks: desktopicon

[Registry]
; "Windows açılınca başlat" ayarı açıksa kaldırırken onu da sil
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "IskambilStudio"; ValueType: none; Flags: uninsdeletevalue

[Run]
; Normal kurulumda "Uygulamayı başlat" kutusu; sessiz kurulumda (otomatik güncelleme)
; uygulama kendiliğinden yeniden açılır.
Filename: "{app}\{#Exe}"; Description: "{cm:LaunchProgram,{#Ad}}"; Flags: nowait postinstall

[UninstallDelete]
Type: files; Name: "{app}\IskambilStudio.eski.exe"
Type: files; Name: "{app}\IskambilStudio.exe.indiriliyor"
