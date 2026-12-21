; Copyright (C) 2026 Matheus Potsclam Barro. GPL-3.0-only.
#ifndef StageDir
  #error Supply /DStageDir with the generated preview package directory
#endif
#ifndef OutputDir
  #error Supply /DOutputDir with the output directory
#endif
[Setup]
AppId={code:InstallIdentity}
AppName=MantiCora (prévia)
AppVersion=0.7.26
AppVerName=MantiCora 0.7.26 (prévia)
AppPublisher=Matheus Potsclam Barro
DefaultDirName={localappdata}\Programs\MantiCora
DefaultGroupName={code:InstallGroup}
UsePreviousLanguage=no
UsePreviousAppDir=yes
UsePreviousGroup=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=MantiCora-0.7.26-setup-BASE-PREVIA
LicenseFile={#StageDir}\LICENSE
InfoBeforeFile={#StageDir}\PREVIA.txt
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\MantiCora.exe
CloseApplications=yes
RestartApplications=no
[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\MantiCora 0.7.26"; Filename: "{app}\MantiCora.exe"; WorkingDir: "{app}"; Comment: "MantiCora 0.7.26"
[Run]
Filename: "{app}\MantiCora.exe"; Description: "Abrir o MantiCora agora"; Flags: postinstall nowait skipifsilent unchecked
[InstallDelete]
Type: files; Name: "{group}\MantiCora.lnk"
Type: files; Name: "{group}\MantiCora {code:OldVersion}.lnk"; Check: HasOldVersion
; Deliberately no UninstallDelete rule for user data or the MantiCora database.

[Code]
var
  PreviousVersion: String;
  DesktopShortcut: TNewCheckBox;

procedure InitializeWizard();
begin
  DesktopShortcut := TNewCheckBox.Create(WizardForm);
  DesktopShortcut.Parent := WizardForm.FinishedPage;
  DesktopShortcut.Caption := 'Criar atalho na área de trabalho';
  DesktopShortcut.Left := WizardForm.RunList.Left;
  DesktopShortcut.Width := WizardForm.RunList.Width;
  DesktopShortcut.Height := ScaleY(22);
  DesktopShortcut.Checked := False;
  DesktopShortcut.Visible := False;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    WizardForm.RunList.Height := ScaleY(44);
    DesktopShortcut.Top := WizardForm.RunList.Top + WizardForm.RunList.Height + ScaleY(4);
    DesktopShortcut.Visible := not WizardSilent;
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpFinished) and DesktopShortcut.Checked and not WizardSilent then
  begin
    try
      CreateShellLink(ExpandConstant('{userdesktop}\MantiCora.lnk'), 'MantiCora 0.7.26',
        ExpandConstant('{app}\MantiCora.exe'), '', ExpandConstant('{app}'),
        ExpandConstant('{app}\MantiCora.exe'), 0, SW_SHOWNORMAL);
    except
      MsgBox('Não foi possível criar o atalho. O programa foi instalado e pode ser aberto pelo menu Iniciar.', mbError, MB_OK);
    end;
  end;
end;

function InstallIdentity(Param: String): String;
begin
  if ExpandConstant('{param:ISOLATEDQA|0}') = '1' then
    Result := '{8B979AF2-3A2C-43DA-B113-BD0FE3A827D2}'
  else
    Result := '{5D2A2A91-644E-4467-B9C0-A8759E978ABF}';
end;

function InstallGroup(Param: String): String;
begin
  if ExpandConstant('{param:ISOLATEDQA|0}') = '1' then Result := 'MantiCora QA isolado'
  else Result := 'MantiCora';
end;

function InitializeSetup(): Boolean;
var
  I: Integer;
begin
  RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' + InstallIdentity('') + '_is1', 'DisplayVersion', PreviousVersion);
  { Only a numeric version may be used as part of a shortcut filename. }
  for I := 1 to Length(PreviousVersion) do
    if Pos(Copy(PreviousVersion, I, 1), '0123456789.') = 0 then
    begin
      PreviousVersion := '';
      Break;
    end;
  Result := True;
end;

function OldVersion(Param: String): String;
begin
  Result := PreviousVersion;
end;

function HasOldVersion(): Boolean;
begin
  Result := PreviousVersion <> '';
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo,
  MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + MemoGroupInfo;
  if HasOldVersion then
    Result := 'Atualizar MantiCora ' + PreviousVersion + ' para 0.7.26.' + NewLine +
      'A biblioteca e os oligos existentes serão preservados.' + NewLine + NewLine + Result;
end;


