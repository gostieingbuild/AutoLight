[Setup]
AppName=AutoLight
AppVersion=1.0
DefaultDirName={autopf}\AutoLight
DefaultGroupName=AutoLight
OutputBaseFilename=AutoLight-Setup
OutputDir=Output
PrivilegesRequired=admin
Compression=lzma2
[Files]
Source: "dist\AutoLight\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{group}\AutoLight"; Filename: "{app}\AutoLight.exe"
Name: "{autodesktop}\AutoLight"; Filename: "{app}\AutoLight.exe"
[Run]
Filename: "{app}\AutoLight.exe"; Description: "AutoLight'ı başlat"; Flags: postinstall nowait skipifsilent
