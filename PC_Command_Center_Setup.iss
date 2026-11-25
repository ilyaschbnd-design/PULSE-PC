#define MyAppName "PulseCDC"
#define MyAppVersion "4.0"
#define MyAppExeName "PulseCDC.exe"

[Setup]
AppId={{A82F7B12-6D91-4A7C-9F11-CC4040000001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\PulseCDC
DefaultGroupName=PulseCDC
OutputDir=Output
OutputBaseFilename=PulseCDC_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\PulseCDC.ico
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; Flags: unchecked
Name: "autostart"; Description: "Запускать вместе с Windows"; Flags: checkedonce

[Files]
Source: "dist\PulseCDC\*"; DestDir: "{app}"; Excludes: "apps.json,control_settings.json,control_token.txt"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist\PulseCDC\_internal\apps.json"; DestDir: "{app}\_internal"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "dist\PulseCDC\_internal\control_settings.json"; DestDir: "{app}\_internal"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "dist\PulseCDC\_internal\control_token.txt"; DestDir: "{app}\_internal"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\PulseCDC"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\PulseCDC"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\PulseCDC"; Filename: "{app}\{#MyAppExeName}"; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить PulseCDC"; Flags: postinstall nowait skipifsilent