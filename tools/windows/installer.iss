; Inno Setup script for the KAIA // ASCENT installer. tools/windows/build.sh compiles it with
;   ISCC /DVersion=1.0.0 /DDist=<the PyInstaller folder> installer.iss
#ifndef Version
  #define Version "1.0.0"
#endif
#ifndef Dist
  #define Dist "..\..\build\windows\dist\KaiaAscent"
#endif
#ifndef Art
  #define Art "..\..\build\windows"
#endif

[Setup]
AppId={{961BA89D-41D6-4ABB-8917-B96D15C03848}
AppName=KAIA ASCENT
AppVersion={#Version}
AppVerName=KAIA // ASCENT {#Version}
AppPublisher=Ekco
AppPublisherURL=https://github.com/Ekco-S64QTN6/KaiaAscent
AppSupportURL=https://github.com/Ekco-S64QTN6/KaiaAscent/issues
DefaultDirName={autopf}\KaiaAscent
DefaultGroupName=KAIA ASCENT
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE
SetupIconFile=..\..\assets\icon\kaia-ascent.ico
UninstallDisplayIcon={app}\KaiaAscent.exe
WizardStyle=modern
WizardSmallImageFile={#Art}\wizard-small.bmp
WizardImageFile={#Art}\wizard.bmp
Compression=lzma2/ultra64
SolidCompression=yes
OutputBaseFilename=KaiaAscent-Setup-{#Version}

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\KAIA ASCENT"; Filename: "{app}\KaiaAscent.exe"
Name: "{group}\Uninstall KAIA ASCENT"; Filename: "{uninstallexe}"
Name: "{autodesktop}\KAIA ASCENT"; Filename: "{app}\KaiaAscent.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KaiaAscent.exe"; Description: "{cm:LaunchProgram,KAIA ASCENT}"; Flags: nowait postinstall skipifsilent
