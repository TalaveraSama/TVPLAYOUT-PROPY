; Instalador de Nebula para Windows 10 y 11. Lo compila windows/build.py.

[Setup]
AppId={{5E0C1B7C-6E0F-4B0E-9D2B-7C0B5C1A6F42}
AppName=Nebula
AppVersion={#Version}
AppVerName=Nebula {#Version}
AppPublisher=TalaveraSama
AppPublisherURL=https://github.com/TalaveraSama/TVPLAYOUT-PROPY
AppSupportURL=https://github.com/TalaveraSama/TVPLAYOUT-PROPY/issues
VersionInfoVersion={#FileVersion}
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
DefaultDirName={autopf}\Nebula
DisableProgramGroupPage=yes
DisableDirPage=auto
LicenseFile=..\LICENSE
SetupIconFile=nebula.ico
UninstallDisplayIcon={app}\nebula.ico
UninstallDisplayName=Nebula
OutputDir=dist
OutputBaseFilename=Nebula-{#Version}-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
; PrepareToInstall stops what is running
CloseApplications=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"
Name: "autostart"; Description: "Iniciar Nebula al entrar en Windows"; Flags: unchecked
Name: "firewall"; Description: "Permitir en el cortafuegos que otros equipos de una red privada abran Nebula (además hay que activarlo en su ventana)"; Flags: unchecked

; Only what is ours: the user may have chosen a directory with other things
[InstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\pgsql"
Type: filesandordirs; Name: "{app}\redis"
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\casparcg"
Type: filesandordirs; Name: "{app}\server"
Type: filesandordirs; Name: "{app}\server-libs"
Type: filesandordirs; Name: "{app}\worker"
Type: filesandordirs; Name: "{app}\worker-libs"
Type: filesandordirs; Name: "{app}\frontend"
Type: filesandordirs; Name: "{app}\launcher"
Type: filesandordirs; Name: "{app}\defaults"
Type: filesandordirs; Name: "{app}\overlays"
Type: filesandordirs; Name: "{app}\licenses"

[Files]
Source: "build\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{code:GetDataDir}"; Flags: uninsneveruninstall

[Icons]
Name: "{autoprograms}\Nebula"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher\nebula_launcher.py"""; WorkingDir: "{app}"; IconFilename: "{app}\nebula.ico"; AppUserModelID: "Nebula.Windows"
Name: "{autodesktop}\Nebula"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher\nebula_launcher.py"""; WorkingDir: "{app}"; IconFilename: "{app}\nebula.ico"; AppUserModelID: "Nebula.Windows"; Tasks: desktopicon
Name: "{autostartup}\Nebula"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher\nebula_launcher.py"" --background"; WorkingDir: "{app}"; IconFilename: "{app}\nebula.ico"; Tasks: autostart
Name: "{autostartup}\Nebula EPG"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\overlays\epg_poller.py"""; WorkingDir: "{app}\overlays"; Tasks: autostart

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Nebula"""; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Nebula"" dir=in action=allow program=""{app}\python\python.exe"" protocol=TCP localport=4455 profile=private"; Flags: runhidden; Tasks: firewall
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher\nebula_launcher.py"""; WorkingDir: "{app}"; Description: "Abrir Nebula ahora"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: """{app}\launcher\nebula_launcher.py"" stop"; Flags: runhidden; RunOnceId: "stop"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Nebula"""; Flags: runhidden; RunOnceId: "firewall"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\pgsql"
Type: filesandordirs; Name: "{app}\redis"
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\casparcg"
Type: filesandordirs; Name: "{app}\server"
Type: filesandordirs; Name: "{app}\server-libs"
Type: filesandordirs; Name: "{app}\worker"
Type: filesandordirs; Name: "{app}\worker-libs"
Type: filesandordirs; Name: "{app}\frontend"
Type: filesandordirs; Name: "{app}\launcher"
Type: filesandordirs; Name: "{app}\defaults"
Type: filesandordirs; Name: "{app}\overlays"
Type: filesandordirs; Name: "{app}\licenses"
Type: files; Name: "{app}\data-dir.txt"
Type: dirifempty; Name: "{app}"

[Code]
var
  DataDirPage: TInputDirWizardPage;

function GetDataDir(Param: String): String;
begin
  Result := RemoveBackslashUnlessRoot(DataDirPage.Values[0]);
end;

procedure InitializeWizard;
begin
  DataDirPage := CreateInputDirPage(wpSelectDir, 'Carpeta de datos',
    '¿Dónde quieres guardar los vídeos y la base de datos?',
    'Aquí se guardan los vídeos, la base de datos y la configuración. Elige un disco de este equipo con espacio de sobra. ' +
    'Al actualizar o desinstalar Nebula, esta carpeta no se borra.',
    False, 'Nebula');
  DataDirPage.Add('');
  DataDirPage.Values[0] := ExpandConstant('{param:DATADIR|}');
  if DataDirPage.Values[0] = '' then
    DataDirPage.Values[0] := GetPreviousData('DataDir', ExpandConstant('{sd}\Nebula'));
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'DataDir', GetDataDir(''));
end;

function DataDirError: String;
var
  DataDir, AppDir: String;
begin
  Result := '';
  DataDir := AddBackslash(GetDataDir(''));
  AppDir := AddBackslash(WizardDirValue);
  if Copy(DataDir, 1, 2) = '\\' then
    Result := 'La base de datos no puede estar en una carpeta de red. Elige un disco de este equipo.'
  else if Length(DataDir) < 4 then
    Result := 'Elige una carpeta, no el disco entero.'
  else if Pos(Lowercase(AppDir), Lowercase(DataDir)) = 1 then
    Result := 'La carpeta de datos no puede estar dentro de la del programa.';
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Error: String;
begin
  Result := True;
  if CurPageID = DataDirPage.ID then begin
    Error := DataDirError;
    if Error <> '' then begin
      SuppressibleMsgBox(Error, mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
end;

procedure StopEpgPoller;
var
  ResultCode: Integer;
begin
  // El poller del EPG usa pythonw.exe y puede bloquear python3.dll al actualizar.
  Exec('powershell.exe',
    '-NoProfile -ExecutionPolicy Bypass -EncodedCommand JABwAHIAbwBjAHMAIAA9ACAARwBlAHQALQBDAGkAbQBJAG4AcwB0AGEAbgBjAGUAIABXAGkAbgAzADIAXwBQAHIAbwBjAGUAcwBzACAAfAAgAFcAaABlAHIAZQAtAE8AYgBqAGUAYwB0ACAAewAgACQAXwAuAE4AYQBtAGUAIAAtAG0AYQB0AGMAaAAgACcAXgBwAHkAdABoAG8AbgB3AD8AXAAuAGUAeABlACQAJwAgAC0AYQBuAGQAIAAkAF8ALgBDAG8AbQBtAGEAbgBkAEwAaQBuAGUAIAAtAGwAaQBrAGUAIAAnACoAZQBwAGcAXwBwAG8AbABsAGUAcgAuAHAAeQAqACcAIAB9ADsAIABmAG8AcgBlAGEAYwBoACAAKAAkAHAAIABpAG4AIAAkAHAAcgBvAGMAcwApACAAewAgAFMAdABvAHAALQBQAHIAbwBjAGUAcwBzACAALQBJAGQAIAAkAHAALgBQAHIAbwBjAGUAcwBzAEkAZAAgAC0ARgBvAHIAYwBlACAALQBFAHIAcgBvAHIAQQBjAHQAaQBvAG4AIABTAGkAbABlAG4AdABsAHkAQwBvAG4AdABpAG4AdQBlACAAfQA=',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Python: String;
  ResultCode: Integer;
begin
  Result := DataDirError;
  StopEpgPoller;
  Python := ExpandConstant('{app}\python\python.exe');
  if (Result = '') and FileExists(Python) then
    if not Exec(Python, ExpandConstant('"{app}\launcher\nebula_launcher.py" stop'),
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
      Result := 'Nebula sigue funcionando. Deténlo desde su ventana y vuelve a intentarlo.';
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo,
  MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + 'Carpeta de datos:' + NewLine +
    Space + GetDataDir('');
  if MemoTasksInfo <> '' then
    Result := Result + NewLine + NewLine + MemoTasksInfo;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Lines: TArrayOfString;
begin
  if CurStep = ssPostInstall then begin
    SetArrayLength(Lines, 1);
    Lines[0] := GetDataDir('');
    if not SaveStringsToUTF8File(ExpandConstant('{app}\data-dir.txt'), Lines, False) then
      RaiseException('No se puede escribir en la carpeta del programa');
  end;
end;
