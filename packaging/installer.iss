; Inno Setup script for Dial-in. Build the app first (pyinstaller packaging/dial-in.spec), then:
;   iscc /DAppVersion=2.0.0 packaging\installer.iss
; packaging\build.ps1 does both. The installer lands in dist\.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef AppURL
  #define AppURL ""
#endif

[Setup]
AppId={{9C99D23D-41F8-4C37-A77B-1714ADEEDC7C}
AppName=Dial-in
AppVersion={#AppVersion}
AppVerName=Dial-in {#AppVersion}
AppPublisher=Dial-in contributors
#if AppURL != ""
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
#endif
; Installs for the current user without admin rights; the wizard offers "all users" too.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\Dial-in
DisableProgramGroupPage=yes
WizardStyle=modern
SetupIconFile=dial-in.ico
UninstallDisplayIcon={app}\Dial-in.exe
UninstallDisplayName=Dial-in
OutputDir=..\dist
OutputBaseFilename=Dial-in-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Dial-in\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Dial-in"; Filename: "{app}\Dial-in.exe"; Comment: "Printer management, diagnosis and slicer tuning"
Name: "{autodesktop}\Dial-in"; Filename: "{app}\Dial-in.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Dial-in.exe"; Description: "{cm:LaunchProgram,Dial-in}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Stop a running copy so its files can be removed.
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Dial-in.exe"; Flags: runhidden; RunOnceId: "StopDialin"

[Code]
// Dial-in keeps printers, checkpoints and slicer backups in %LOCALAPPDATA%\Dial-in.
// Uninstalling leaves them unless the user says otherwise (never in a silent uninstall).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\Dial-in');
    if DirExists(DataDir) and not UninstallSilent then
      if MsgBox('Also delete your Dial-in data?' #13#10 #13#10 +
                'This removes your printer list, change history and the backups of your slicer presets in:' #13#10 +
                DataDir + #13#10 #13#10 + 'Choose No to keep them for a later reinstall.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
