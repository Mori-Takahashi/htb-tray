[Setup]
AppId=MoriTakahashi.htb-tray
AppName=htb-tray
AppVersion={#AppVersion}
AppPublisher=Mori-Takahashi
DefaultDirName={localappdata}\Programs\htb-tray
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist
OutputBaseFilename=htb-tray_{#AppVersion}_windows_x64
UninstallDisplayIcon={app}\htb-tray.exe
WizardStyle=modern
AppMutex=Local\MoriTakahashi.htb-tray
[Files]
Source: "..\build\htb-tray.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"
[Icons]
Name: "{userprograms}\htb-tray"; Filename: "{app}\htb-tray.exe"
[Run]
Filename: "{app}\htb-tray.exe"; Description: "Start htb-tray"; Flags: nowait postinstall skipifsilent
