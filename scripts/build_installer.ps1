[CmdletBinding(DefaultParameterSetName='Offline')]
param(
    [string]$Compiler = 'ISCC.exe',
    [Parameter(ParameterSetName='Offline')][string]$OfflineWebView,
    [Parameter(ParameterSetName='Online', Mandatory)][switch]$Online
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cache = Join-Path $root 'build/installer-tools'
$stage = Join-Path $root 'build/installer-app'
$output = Join-Path $root 'release'
New-Item -ItemType Directory -Force -Path $cache | Out-Null

function Get-BuildAsset([string]$Url, [string]$Path) {
    if (Test-Path -LiteralPath $Path) { return }
    $temp = "$Path.download"
    curl.exe -fLsS --retry 2 $Url -o $temp
    if ($LASTEXITCODE) { throw "Download failed: $Url" }
    Move-Item -LiteralPath $temp -Destination $Path
}

[array]$modeFlags = @()
if ($Online) {
    $runtimePath = Join-Path $cache 'MicrosoftEdgeWebview2Setup.exe'
    $expectedHash = 'FC2972DA71D43E0C57B8D85A5CB9B200ED221F723CF43052D08CA722EB0BB22E'
    $modeFlags = @('/DOnlineInstaller')
    Get-BuildAsset 'https://msedge.sf.dl.delivery.mp.microsoft.com/filestreamingservice/files/cc1101bc-3d8a-4c67-8678-b753ccdc08ad/MicrosoftEdgeWebview2Setup.exe' $runtimePath
} else {
    $runtimePath = $OfflineWebView
    $expectedHash = '47BC51387AFF95C1275CE38CFBBB5FBAB99B43B33214049877BBCDBCC7A970D5'
    if (-not $runtimePath) {
        $runtimePath = Join-Path $cache 'MicrosoftWebView2-x64.exe'
        Get-BuildAsset 'https://msedge.sf.dl.delivery.mp.microsoft.com/filestreamingservice/files/63f7af19-5d22-43ab-af18-239a7b23b84c/MicrosoftEdgeWebView2RuntimeInstallerX64.exe' $runtimePath
    }
}
$runtime = Get-Item -LiteralPath $runtimePath
$signature = Get-AuthenticodeSignature -LiteralPath $runtime.FullName
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(^|, )CN=Microsoft Corporation(,|$)' -or
    (Get-FileHash -LiteralPath $runtime.FullName).Hash -ne $expectedHash) {
    throw "WebView2 installer signature or checksum mismatch: $runtimePath"
}
$language = Join-Path $cache 'ChineseSimplified.isl'
Get-BuildAsset 'https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/Files/Languages/Unofficial/ChineseSimplified.isl' $language
if ((Get-FileHash -LiteralPath $language).Hash -ne '7D544B9BB1D142CFA11F2E5D3CC8ABE2E55F8E066C5124E3772675AA236E1278') {
    throw 'Chinese installer translation checksum mismatch'
}
$python = Join-Path $root '.venv/Scripts/python.exe'
& $python (Join-Path $PSScriptRoot 'package_desktop.py') --public --distpath $stage
if ($LASTEXITCODE) { throw 'Desktop packaging failed' }
$version = (Get-Content -Raw -Encoding utf8 (Join-Path $root 'package.json') | ConvertFrom-Json).version
& $Compiler @modeFlags "/DGameVersion=$version" "/DAppDirectory=$stage/Gamefolio" "/DOutputDirectory=$output" `
    "/DIconFile=$root/build/desktop-ui/gamefolio.ico" "/DWebViewInstaller=$($runtime.FullName)" `
    "/DChineseLanguage=$language" (Join-Path $PSScriptRoot 'gamefolio.iss')
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
