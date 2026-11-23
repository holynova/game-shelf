param(
    [string]$Compiler = 'ISCC.exe',
    [string]$OfflineWebView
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

if (-not $OfflineWebView) {
    $OfflineWebView = Join-Path $cache 'MicrosoftWebView2-x64.exe'
    # Pinned destination of Microsoft's x64 Evergreen Standalone Installer link (2124701).
    Get-BuildAsset 'https://msedge.sf.dl.delivery.mp.microsoft.com/filestreamingservice/files/63f7af19-5d22-43ab-af18-239a7b23b84c/MicrosoftEdgeWebView2RuntimeInstallerX64.exe' $OfflineWebView
}
$runtime = Get-Item -LiteralPath $OfflineWebView
$signature = Get-AuthenticodeSignature -LiteralPath $runtime.FullName
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(^|, )CN=Microsoft Corporation(,|$)' -or
    (Get-FileHash -LiteralPath $runtime.FullName).Hash -ne '47BC51387AFF95C1275CE38CFBBB5FBAB99B43B33214049877BBCDBCC7A970D5') {
    throw "Expected Microsoft's signed standalone x64 WebView2 installer: $OfflineWebView"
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
& $Compiler "/DGameVersion=$version" "/DAppDirectory=$stage/Gamefolio" "/DOutputDirectory=$output" `
    "/DIconFile=$root/build/desktop-ui/gamefolio.ico" "/DWebViewInstaller=$($runtime.FullName)" `
    "/DChineseLanguage=$language" (Join-Path $PSScriptRoot 'gamefolio.iss')
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
