param([switch]$NoWindows, [switch]$Qa)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$live = Join-Path $root 'apps\live-director'
$spider = Join-Path $root 'tools\douyin-listener'
$runtime = Join-Path $root 'runtime'
$dir = if ($Qa) { Join-Path $runtime 'suite-qa' } else { $runtime }
$logDir = Join-Path $dir 'suite-logs'
$musicPort = if ($Qa) { 18830 } else { 18771 }
$dancePort = if ($Qa) { 18831 } else { 18790 }
$livePort = if ($Qa) { 18832 } else { 18792 }
$env:MUSIC_INTERNAL_PORT = [string]$musicPort
$env:DANCE_PORT = [string]$dancePort
$env:LIVE_PORT = [string]$livePort
$env:LIVE_DATA_DIR = Join-Path $dir 'live-director'
$env:LIVE_PRIVATE_DIR = Join-Path $runtime 'private\live-director'
$env:LIVE_DANCE_ROOT = $root
$env:PYTHONUTF8 = '1'
$musicExe = Join-Path $root 'tools\go-music-dl\bin\music-dl.exe'
$dancePy = Join-Path $root '.venv-dance\Scripts\python.exe'
$livePy = Join-Path $live '.venv\Scripts\python.exe'
$spiderPy = Join-Path $spider '.venv\Scripts\python.exe'
$danceEntry = Join-Path $PSScriptRoot 'serve-dance-suite.py'
$liveEntry = Join-Path $live 'live.py'
$watchEntry = Join-Path $live 'listen_douyin.py'
$musicHome = Join-Path $dir 'go-music-dl'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$room = if ($env:LIVE_ROOM_SHORT) { $env:LIVE_ROOM_SHORT } else { '785355027591' }
if ($room -notmatch '^[1-9]\d{0,29}$') { throw 'Invalid LIVE_ROOM_SHORT.' }

function Get-Listeners([int]$port) {
    @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
function Confirm-PortOwner([int]$port, [string]$marker, [string]$exactExe = '') {
    $rows = @(Get-Listeners $port)
    foreach ($row in $rows) {
        $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($row.OwningProcess)"
        $parent = if ($owner) { Get-CimInstance Win32_Process -Filter "ProcessId=$($owner.ParentProcessId)" }
        if ($row.LocalAddress -ne '127.0.0.1' -or -not $owner) { throw "Port $port is not a suite-owned loopback listener." }
        if ($exactExe) { $valid = $owner.ExecutablePath -eq $exactExe }
        else { $valid = ($owner.Name -eq 'python.exe' -and $owner.CommandLine -match ([regex]::Escape($marker))) }
        if (-not $valid -and $port -eq $dancePort -and -not $Qa) {
            # run-dance.cmd can already be serving the same project. Verify its venv parent and the exact module.
            $valid = $parent.ExecutablePath -eq $dancePy -and $owner.CommandLine -match '\buvicorn\s+src\.dance\.web:app\s'
        }
        if (-not $valid) { throw "Port $port is occupied by PID $($row.OwningProcess) outside this suite. No process was stopped." }
    }
    return $rows.Count -gt 0
}
function Start-Helper([string]$exe, [string[]]$argsList, [string]$label, [string]$workdir) {
    [void](New-Item -ItemType Directory -Path $logDir -Force)
    $log = Join-Path $logDir "$label-$stamp"
    $commandLine = ($argsList | ForEach-Object { '"' + $_ + '"' }) -join ' '
    $child = Start-Process -FilePath $exe -ArgumentList $commandLine -WorkingDirectory $workdir -WindowStyle Hidden `
        -RedirectStandardOutput "$log.out.log" -RedirectStandardError "$log.err.log" -PassThru
    return @{ Process = $child; Log = "$log.err.log" }
}
function Wait-Ready([string]$url, [string]$label, $started) {
    $limit = [DateTime]::UtcNow.AddSeconds(45)
    do {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 3
            if ($r.StatusCode -eq 200) { Write-Host "Ready: $label"; return }
        } catch {}
        if ($started -and $started.Process.HasExited) { break }
        Start-Sleep -Milliseconds 650
    } while ([DateTime]::UtcNow -lt $limit)
    $hint = if ($started) { $started.Log } else { $logDir }
    throw "$label did not become ready. See $hint"
}

$mode = if ($Qa) { 'QA' } else { 'Formal' }
$mutex = [System.Threading.Mutex]::new($false, "Local\AgentDanceLiveSuite$mode")
$locked = $false
try {
    try { $locked = $mutex.WaitOne(90000) } catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another suite launcher is still starting.' }
    $required = @($musicExe,$dancePy,$livePy)
    if (-not $Qa) { $required += $spiderPy }
    foreach ($file in $required) { if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing runtime: $file" } }
    $musicRunning = Confirm-PortOwner $musicPort '' $musicExe
    $danceRunning = Confirm-PortOwner $dancePort $danceEntry
    $liveRunning = Confirm-PortOwner $livePort $liveEntry
    if ($Qa -and -not (Test-Path -LiteralPath (Join-Path $musicHome 'data\settings.db'))) {
        throw 'Missing isolated QA music settings snapshot. Refusing to use production data.'
    }
    $music = if (-not $musicRunning) {
        [void](New-Item -ItemType Directory -Path $musicHome -Force)
        Start-Helper $musicExe @('web','--desktop','--port',[string]$musicPort) 'music' $musicHome
    }
    Wait-Ready "http://127.0.0.1:$musicPort/music/api/ai/index" 'music backend' $music
    if (-not (Confirm-PortOwner $musicPort '' $musicExe)) { throw 'Music has no loopback listener.' }
    $dance = if (-not $danceRunning) { Start-Helper $dancePy @('-B',$danceEntry) 'dance' $root }
    Wait-Ready "http://127.0.0.1:$dancePort/music/api/ai/index" 'dance + music' $dance
    if (-not (Confirm-PortOwner $dancePort $danceEntry)) { throw 'Dance has no loopback listener.' }
    $director = if (-not $liveRunning) { Start-Helper $livePy @('-B','-u',$liveEntry,'--port',[string]$livePort) 'director' $live }
    Wait-Ready "http://127.0.0.1:$livePort/api/state" 'live director' $director
    if (-not (Confirm-PortOwner $livePort $liveEntry)) { throw 'Director has no loopback listener.' }
    if (-not $Qa) {
        $watchers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
            $_.CommandLine -match ([regex]::Escape($watchEntry)) -and
            $_.CommandLine -match ('--short"?\s+"?' + [regex]::Escape($room) + '"?(?:\s|$)')
        })
        if (-not $watchers.Count) {
            $watcher = Start-Helper $spiderPy @('-B','-u',$watchEntry,'--spider',$spider,'--log-dir',(Join-Path $env:LIVE_DATA_DIR 'douyin'),'--short',$room,'--director-port',[string]$livePort) 'watcher' $live
            Start-Sleep -Seconds 2
            if ($watcher.Process.HasExited) { throw "Douyin watcher could not start. See $($watcher.Log)" }
        }
        Write-Host 'Douyin watcher process ready. Actual room/connection status is shown in the director.'
    }
    Write-Host "Director: http://127.0.0.1:$livePort/   Dance + music: http://127.0.0.1:$dancePort/dance/"
    if (-not $NoWindows -and -not $Qa) { Start-Process "http://127.0.0.1:$livePort/" }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
