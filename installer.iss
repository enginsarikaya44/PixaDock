; Inno Setup 6 betigi - build.bat once dist\PixaDock klasorunu uretir, sonra bu dosya derlenir.
#define MyAppName "PixaDock"
#ifndef MyAppVersion
  #define MyAppVersion "1.4.0"
#endif
#define MyAppExe "PixaDock.exe"

[Setup]
; AppId eski "Taskbar Dock" kurulumuyla ayni: yeni surum onun uzerine yukseltme olarak kurulur
AppId={{B7C1A3E2-5D4F-4C6A-9E21-7A0F3D8B5C11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=PixaDock
DefaultDirName={autopf}\PixaDock
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer_output
OutputBaseFilename=PixaDock-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; Program (yeni ya da eski adla) calisirken kurulum/kaldirma yapilirsa kapatmayi onerir
AppMutex=PixaDockSingleInstance,TaskbarDockSingleInstance
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "{cm:StartWithWindows}"

[CustomMessages]
turkish.StartWithWindows=Windows ile birlikte başlat
english.StartWithWindows=Start with Windows
turkish.LaunchNow=PixaDock'u şimdi başlat
english.LaunchNow=Launch PixaDock now

[InstallDelete]
; eski adla (Taskbar Dock) kurulmuş dosya ve kısayolları temizle
Type: files; Name: "{app}\TaskbarDock.exe"
Type: files; Name: "{autoprograms}\Taskbar Dock.lnk"
Type: files; Name: "{autodesktop}\Taskbar Dock.lnk"

[Files]
Source: "dist\PixaDock\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
; Programdaki "Windows ile başlat" seçeneğiyle aynı değer adı: ikisi birbirini yansıtır
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "PixaDock"; ValueData: """{app}\{#MyAppExe}"""; Flags: uninsdeletevalue; Tasks: startup
; eski adla kalmış başlangıç kaydını kaldır
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "TaskbarDock"; Flags: deletevalue

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchNow}"; Flags: nowait postinstall skipifsilent
; Uygulama içi güncelleme sessiz kurulum yapar: bittiğinde programı yeniden başlat
Filename: "{app}\{#MyAppExe}"; Flags: nowait skipifnotsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#MyAppExe}"; Flags: runhidden; RunOnceId: "KillPixaDock"
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM TaskbarDock.exe"; Flags: runhidden; RunOnceId: "KillTaskbarDock"
