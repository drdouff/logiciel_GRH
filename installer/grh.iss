#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{B3E0F7A2-5C1D-4C58-9A57-0A1B2C3D4E5F}
AppName=GRH
AppVersion={#AppVersion}
AppPublisher=GRH
DefaultDirName={autopf}\GRH
DefaultGroupName=GRH
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=GRH-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=yes
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le bureau"

[Files]
Source: "..\backend\dist\GRH\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\GRH"; Filename: "{app}\GRH.exe"
Name: "{autodesktop}\GRH"; Filename: "{app}\GRH.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GRH.exe"; Description: "Lancer GRH"; Flags: nowait postinstall skipifsilent
Filename: "{app}\GRH.exe"; Flags: nowait; Check: WizardSilent
