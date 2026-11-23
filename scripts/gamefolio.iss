[Setup]
AppId=Gamefolio
AppName=游匣 Gamefolio
AppVersion={#GameVersion}
AppPublisher=holynova
AppPublisherURL=https://github.com/holynova/game-shelf
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.18362
DefaultDirName={localappdata}\Programs\Gamefolio
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\Gamefolio.exe
SetupIconFile={#IconFile}
WizardStyle=modern
OutputDir={#OutputDirectory}
#ifdef OnlineInstaller
OutputBaseFilename=Gamefolio-{#GameVersion}-Windows-x64-Online-Setup
Compression=lzma2/max
SolidCompression=yes
#else
OutputBaseFilename=Gamefolio-{#GameVersion}-Windows-x64-Setup
Compression=lzma2/fast
SolidCompression=no
#endif
SetupLogging=yes

[Languages]
Name: "zh"; MessagesFile: "{#ChineseLanguage}"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "{#WebViewInstaller}"; DestName: "WebView2Setup.exe"; Flags: dontcopy nocompression
Source: "{#AppDirectory}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\游匣 Gamefolio"; Filename: "{app}\Gamefolio.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\Gamefolio.exe"; Description: "{cm:LaunchProgram,游匣 Gamefolio}"; Flags: nowait postinstall skipifsilent

[CustomMessages]
zh.NetMissing=请先通过 Windows 更新安装或修复 Microsoft .NET Framework 4.8 或更高版本，再重新运行安装程序。
en.NetMissing=Install or repair Microsoft .NET Framework 4.8 or newer through Windows Update, then run Setup again.
zh.RuntimeStatus=正在安装 Microsoft Edge WebView2 Runtime…
en.RuntimeStatus=Installing Microsoft Edge WebView2 Runtime…
#ifdef OnlineInstaller
zh.RuntimeFailed=WebView2 Runtime 未能完成安装。请检查网络连接后重试，或使用游匣离线安装包。微软安装程序返回码为 %1。
en.RuntimeFailed=WebView2 Runtime setup could not finish. Check your network connection or use the Gamefolio offline installer. Microsoft installer result: %1.
#else
zh.RuntimeFailed=WebView2 Runtime 未能完成安装。请重启电脑后重试。安装日志中的微软返回码为 %1。
en.RuntimeFailed=WebView2 Runtime setup did not complete. Restart Windows and try again. Microsoft installer result: %1.
#endif
zh.RuntimeRestart=WebView2 需要重启。请重启 Windows，再次打开游匣安装程序。
en.RuntimeRestart=Restart Windows to finish installing WebView2, then run Gamefolio Setup again.

[Code]
function SupportedWebViewVersion(Version: String): Boolean;
begin
  { The gallery layout uses container queries and dynamic viewport units. }
  Result := StrToIntDef(Copy(Version, 1, Pos('.', Version) - 1), 0) >= 109;
end;

function HasWebView2: Boolean;
var
  Version: String;
  Key: String;
begin
  Key := 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Result := RegQueryStringValue(HKLM32, Key, 'pv', Version) and
            SupportedWebViewVersion(Version);
  if not Result then
    Result := RegQueryStringValue(HKCU, Key, 'pv', Version) and
              SupportedWebViewVersion(Version);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  NetRelease: Cardinal;
  Code: Integer;
begin
  Result := '';
  if not RegQueryDWordValue(HKLM32, 'Software\Microsoft\NET Framework Setup\NDP\v4\Full',
                            'Release', NetRelease) or (NetRelease < 528040) then
  begin
    Result := CustomMessage('NetMissing');
    Exit;
  end;
  if HasWebView2 then
  begin
    Log('WebView2 Runtime is present.');
    Exit;
  end;
  WizardForm.PreparingLabel.Caption := CustomMessage('RuntimeStatus');
  ExtractTemporaryFile('WebView2Setup.exe');
  if not Exec(ExpandConstant('{tmp}\WebView2Setup.exe'), '/silent /install', '',
              SW_HIDE, ewWaitUntilTerminated, Code) then
  begin
    Log('Cannot start WebView2 installer: ' + SysErrorMessage(Code));
    Result := FmtMessage(CustomMessage('RuntimeFailed'), [IntToStr(Code)]);
    Exit;
  end;
  Log('WebView2 installer exit code: ' + IntToStr(Code));
  if (Code = 3010) or (Code = 1641) then
  begin
    NeedsRestart := True;
    Result := CustomMessage('RuntimeRestart');
  end
  else if not HasWebView2 then
    Result := FmtMessage(CustomMessage('RuntimeFailed'), [IntToStr(Code)]);
end;
