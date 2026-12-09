param([switch]$Offline)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$build = Join-Path $root 'runtime\desktop-build'
$out = Join-Path $root 'runtime\desktop'
[void](New-Item -ItemType Directory -Force -Path $build,$out)
$version = '1.0.3856.49'
$hash = 'BC0F76EB911B569838DC4AA8F8D325269B966BEDB592863D26211AEF3A099F1A'
$pkg = Join-Path $build "webview2.$version.nupkg"
if (-not (Test-Path -LiteralPath $pkg)) {
    if ($Offline) { throw "Missing cached WebView2 SDK: $pkg" }
    $url = "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg"
    $tmp = "$pkg.$PID.download"
    Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing -TimeoutSec 90
    if ((Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash -ne $hash) { throw 'WebView2 SDK hash mismatch.' }
    [IO.File]::Move($tmp,$pkg)
}
if ((Get-FileHash -LiteralPath $pkg -Algorithm SHA256).Hash -ne $hash) { throw 'Cached WebView2 SDK hash mismatch.' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($pkg)
try {
    foreach ($asset in @('lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.Wpf.dll','runtimes/win-x64/native/WebView2Loader.dll')) {
        $item = $zip.GetEntry($asset)
        if (-not $item) { throw "Missing SDK file: $asset" }
        [IO.Compression.ZipFileExtensions]::ExtractToFile($item,(Join-Path $out ([IO.Path]::GetFileName($asset))),$true)
    }
} finally { $zip.Dispose() }
$fx = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$csc = Join-Path $fx 'csc.exe'
$refs = @('WPF\WindowsBase.dll','WPF\PresentationCore.dll','WPF\PresentationFramework.dll','System.Net.Http.dll','System.Web.Extensions.dll','System.Xaml.dll') |
    ForEach-Object { '/r:'+(Join-Path $fx $_) }
$refs += @('Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.Wpf.dll') | ForEach-Object { '/r:'+(Join-Path $out $_) }
$files = @('Desktop.cs','StageWindow.cs') | ForEach-Object { Join-Path $PSScriptRoot $_ }
& $csc /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/out:$(Join-Path $out 'BigFishManager.exe')" @refs @files
if ($LASTEXITCODE -ne 0) { throw 'Desktop compilation failed.' }
Write-Host (Join-Path $out 'BigFishManager.exe')
