[Setup]
AppName=AutoLight
AppVersion=3.2
DefaultDirName={autopf}\AutoLight
DefaultGroupName=AutoLight
OutputBaseFilename=AutoLight-Setup
OutputDir=Output
PrivilegesRequired=admin
Compression=lzma2
SetupIconFile=AutoLight.ico
UninstallDisplayIcon={app}\AutoLight.exe
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
[Files]
Source: "dist\AutoLight\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{group}\AutoLight"; Filename: "{app}\AutoLight.exe"
Name: "{autodesktop}\AutoLight"; Filename: "{app}\AutoLight.exe"
[Run]
Filename: "{app}\AutoLight.exe"; Description: "AutoLight"; Flags: postinstall nowait skipifsilent
