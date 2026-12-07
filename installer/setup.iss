; Inno Setup script: wraps the PyInstaller folder into one Windows installer. Build with installer\build.ps1.
#define AppName "Price Change Explainer"
#define AppVersion "1.0.1"
#define AppExe "PriceChangeExplainer.exe"
#define DataFolder "PriceChangeExplainer"

[Setup]
AppId={{6F3B2C1E-8A4D-4E5B-9C7A-2D1F0B3E4A51}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Mohamad Aniq Safwan
DefaultDirName={autopf}\PriceChangeExplainer
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\build
OutputBaseFilename=PriceChangeExplainer-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#AppName}

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\PriceChangeExplainer\*"; DestDir: "{app}"; Excludes: "_internal\sample_data\*"; Flags: recursesubdirs ignoreversion
Source: "..\dist\PriceChangeExplainer\_internal\sample_data\*"; DestDir: "{app}\_internal\sample_data"; Attribs: readonly; Flags: recursesubdirs ignoreversion overwritereadonly uninsremovereadonly

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName} now"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\{#DataFolder}');
    if DirExists(DataDir) then
      if MsgBox('Also remove my data (settings, AI key and run log)?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
