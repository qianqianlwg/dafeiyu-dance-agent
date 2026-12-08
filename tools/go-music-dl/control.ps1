param(
    [ValidateSet('start','stop')][string]$Action = 'start',
    [switch]$OpenBrowser,
    [ValidateRange(1,65535)][int]$Port = 18771,
    [string]$RuntimeDir = (Join-Path $PSScriptRoot '..\..\runtime\go-music-dl')
)
$ErrorActionPreference = 'Stop'
$RuntimeDir = [System.IO.Path]::GetFullPath($RuntimeDir)
[void](New-Item -ItemType Directory -Path $RuntimeDir -Force)
$baseUrl = "http://127.0.0.1:$port/music"
$exe = Join-Path $PSScriptRoot 'bin\music-dl.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing release binary: $exe" }
function Get-Listeners {
    @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}
function Test-OwnListener($listener) {
    $owner = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
    return ($null -ne $owner -and $owner.Path -eq $exe)
}
$listeners = @(Get-Listeners)
if ($Action -eq 'stop') {
    $owned = @($listeners | Where-Object { Test-OwnListener $_ } | Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($ownerId in $owned) { Stop-Process -Id $ownerId -ErrorAction Stop }
    if ($owned.Count) { Write-Output "Stopped go-music-dl on port $port." }
    else { Write-Output 'No go-music-dl instance from this installation is listening.' }
    exit 0
}
if ($listeners.Count) {
    foreach ($listener in $listeners) {
        if ($listener.LocalAddress -ne '127.0.0.1' -or -not (Test-OwnListener $listener)) {
            throw "Port $port is already in use by another or non-loopback listener."
        }
    }
} else {
    $logs = Join-Path $RuntimeDir 'logs'
    [void](New-Item -ItemType Directory -Path $logs -Force)
    # The release's desktop mode binds to loopback; the normal web mode does not.
    $child = Start-Process -FilePath $exe -ArgumentList @('web','--desktop','--port',"$port") `
        -WorkingDirectory $RuntimeDir -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logs 'stdout.log') `
        -RedirectStandardError (Join-Path $logs 'stderr.log')
    try {
        $ready = $false
        for ($i = 0; $i -lt 12; $i++) {
            $child.Refresh()
            if ($child.HasExited) { throw "go-music-dl exited with code $($child.ExitCode). Check logs." }
            $now = @(Get-Listeners)
            if ($now.Count) {
                if (@($now | Where-Object { $_.LocalAddress -ne '127.0.0.1' -or $_.OwningProcess -ne $child.Id }).Count) {
                    throw 'An unexpected listener was found. Startup cancelled.'
                }
                $ready = $true
                break
            }
            Start-Sleep -Milliseconds 300
        }
        if (-not $ready) { throw 'go-music-dl did not open its local port. Check logs.' }
    } catch {
        $child.Refresh()
        if (-not $child.HasExited) { Stop-Process -Id $child.Id -ErrorAction SilentlyContinue }
        throw
    }
}
Write-Output $baseUrl
if ($OpenBrowser) { Start-Process 'http://127.0.0.1:18790/music' }
