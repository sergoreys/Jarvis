#define AppVersion "3.1.0"
#ifdef FastCompression
#define CompressionMode "none"
#else
#define CompressionMode "lzma2/fast"
#endif
[Setup]
AppId=JARVIS-AI-Studio
AppName=JARVIS AI Studio
AppVersion={#AppVersion}
DefaultDirName={autopf}\JARVIS AI Studio
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release
OutputBaseFilename=JARVIS_AI_Studio_Setup
Compression={#CompressionMode}
#ifdef FastCompression
SolidCompression=no
#else
SolidCompression=yes
#endif
UsePreviousAppDir=no
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\runtime\JARVIS AI Studio.exe
[Files]
Source: "dist\JARVIS AI Studio\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\JARVIS AI Studio"; Filename: "{app}\runtime\JARVIS AI Studio.exe"
Name: "{userdesktop}\JARVIS AI Studio"; Filename: "{app}\runtime\JARVIS AI Studio.exe"
[Run]
Filename: "{app}\runtime\JARVIS AI Studio.exe"; Description: "Launch JARVIS AI Studio"; Flags: nowait postinstall skipifsilent runasoriginaluser
