; Inno Setup installer for Silumin-Vostok AHF Control.
; Compile with: ISCC.exe /DAppVersion=1.8.32 installer\AHF-Silumin.iss
#ifndef AppVersion
  #define AppVersion "1.8.32"
#endif

#define AppName "Silumin-Vostok AHF Control"
#define AppExe "Silumin-Vostok_AHF_Control.exe"

[Setup]
AppId={{B7BBE7C4-25A5-4C3E-9E85-3AFC0A1B0001}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Silumin-Vostok
DefaultDirName={localappdata}\Programs\Silumin-Vostok AHF Control
DefaultGroupName=Silumin-Vostok AHF Control
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=AHF-Silumin-Setup
SetupIconFile=..\ui\assets\silumin_vostok.ico
UninstallDisplayIcon={app}\{#AppExe}
WizardStyle=modern
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=Silumin-Vostok
VersionInfoDescription=Silumin-Vostok AHF Control Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
english.CreateDesktopIcon=Create a desktop shortcut
russian.CreateDesktopIcon=Создать ярлык на рабочем столе
english.AdditionalShortcuts=Additional shortcuts:
russian.AdditionalShortcuts=Дополнительные ярлыки:
english.LaunchApp=Launch Silumin-Vostok AHF Control
russian.LaunchApp=Запустить Silumin-Vostok AHF Control

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalShortcuts}"

[Files]
Source: "..\dist\Silumin-Vostok_AHF_Control\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Silumin-Vostok AHF Control"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\Silumin-Vostok AHF Control"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchApp}"; Flags: postinstall nowait skipifsilent
