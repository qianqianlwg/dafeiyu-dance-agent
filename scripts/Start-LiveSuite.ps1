param([switch]$NoWindows, [switch]$Qa, [switch]$Restart, [switch]$Stop,
    [ValidateSet('All','Director','Dance')][string]$Scope = 'All')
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
$watchDir = Join-Path $env:LIVE_DATA_DIR 'douyin'
if ($Stop -and $Restart) { throw 'Stop and Restart cannot be combined.' }
$manageDirector = $Scope -ne 'Dance'
$manageDance = $Scope -ne 'Director'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$room = if ($env:LIVE_ROOM_SHORT) { $env:LIVE_ROOM_SHORT } else { '785355027591' }
if ($room -notmatch '^[1-9]\d{0,29}$') { throw 'Invalid LIVE_ROOM_SHORT.' }

function Get-Listeners([int]$port) {
    @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
function Get-PortOwners([int]$port, [string]$marker, [string]$exactExe = '') {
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
        $owner
    }
}
function Confirm-PortOwner([int]$port, [string]$marker, [string]$exactExe = '') {
    return @(Get-PortOwners $port $marker $exactExe).Count -gt 0
}
function Get-Watchers {
    $marker = [regex]::Escape($watchEntry)
    $logMarker = '--log-dir"?\s+"?' + [regex]::Escape($watchDir) + '"?(?:\s|$)'
    $portMarker = '--director-port"?\s+"?' + $livePort + '"?(?:\s|$)'
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
        $_.CommandLine -match $marker -and $_.CommandLine -match $logMarker -and $_.CommandLine -match $portMarker
    }
}
function Write-JsonAtomic([string]$path, $value) {
    [void](New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force)
    $tmp = "$path.$PID.tmp"
    [IO.File]::WriteAllText($tmp, ($value | ConvertTo-Json -Depth 5 -Compress), [Text.UTF8Encoding]::new($false))
    if ([IO.File]::Exists($path)) { [IO.File]::Replace($tmp, $path, [NullString]::Value) }
    else { [IO.File]::Move($tmp, $path) }
}
function Stop-Verified($owners) {
    foreach ($saved in $owners) {
        $procId = [int]$saved.ProcessId
        $handle = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if (-not $handle) { continue }
        # Open a handle to this process before checking for PID reuse.
        try { [void]$handle.Handle } catch { if ($handle.HasExited) { continue }; throw }
        $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$procId"
        if (-not $owner) { continue }
        if ($owner.CreationDate -ne $saved.CreationDate -or $owner.CommandLine -cne $saved.CommandLine) {
            throw "PID $procId changed after preflight. Restart interrupted."
        }
        if (-not $handle.HasExited) { $handle.Kill() }
        if (-not $handle.WaitForExit(8000)) { throw "PID $procId did not stop." }
    }
}
function Get-ExitDependents($owners, [bool]$includeMusicWorker) {
    if (-not @($owners).Count) { return }
    $rows = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
    foreach ($owner in $owners) {
        $rows | Where-Object {
            $_.ProcessId -eq $owner.ParentProcessId -and $_.CreationDate -le $owner.CreationDate -and
            $_.CommandLine -ceq $owner.CommandLine -and $_.ExecutablePath -in @($livePy,$dancePy,$spiderPy)
        }
        if ($includeMusicWorker) {
            $workers = @($rows | Where-Object { $_.ParentProcessId -eq $owner.ProcessId -and
                $_.CreationDate -ge $owner.CreationDate -and $_.CommandLine -match '\b-m\s+scripts\.music_worker\b' })
            $workers
            $rows | Where-Object { $_.ParentProcessId -in $workers.ProcessId -and
                $_.CommandLine -match '\b-m\s+scripts\.music_worker\b' }
        }
    }
}
function Wait-DependentsExit($rows) {
    if (-not @($rows).Count) { return }
    $limit = [DateTime]::UtcNow.AddSeconds(15)
    do {
        $remaining = @($rows | Where-Object {
            $check = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.ProcessId)"
            $check -and $check.CreationDate -eq $_.CreationDate -and $check.CommandLine -ceq $_.CommandLine
        })
        if (-not $remaining.Count) { return }
        Start-Sleep -Milliseconds 350
    } while ([DateTime]::UtcNow -lt $limit)
    throw 'Suite helper process is still exiting; shutdown could not be verified.'
}
function Get-DirectorShutdownBlockers($state, [bool]$requireOffline, [bool]$allowOfflineSpeech, [bool]$allowLocalOutput) {
    if ($state.douyin.status -eq 'live') { 'room is live' }
    elseif ($requireOffline -and $state.douyin.status -ne 'offline') { 'room status is unknown' }
    if ($state.output -and -not $allowLocalOutput) { 'capture is still enabled' }
    if ($state.current -and -not $allowLocalOutput) { 'a program is playing' }
    if ($state.busy -or $state.pending) { 'director has unfinished dispatch work' }
    if (@($state.queue | Where-Object { $_ -and -not $_.planned -and
            (-not $allowOfflineSpeech -or $_.kind -ne 'speech') }).Count) {
        'unresolved transient program in queue'
    }
}
function Stop-OfflineStage([string]$origin) {
    # Use the existing authenticated director control, also supported by older suite processes.
    $session = Invoke-RestMethod "$origin/api/session" -TimeoutSec 5
    if (-not $session.token) { throw 'Could not obtain the local director session.' }
    $reply = Invoke-RestMethod "$origin/api/control" -Method Post -TimeoutSec 5 -ContentType 'application/json' `
        -Headers @{ Origin=$origin; 'X-Live-Key'=$session.token } -Body '{"action":"stop"}'
    if ($reply.status -ne 'ok') { throw 'Director did not acknowledge stopping local output.' }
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
    if (-not $Stop) {
        $required = @($musicExe,$dancePy)
        if ($manageDirector) { $required += $livePy; if (-not $Qa) { $required += $spiderPy } }
        foreach ($file in $required) { if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing runtime: $file" } }
    }
    $musicOwners = @(Get-PortOwners $musicPort '' $musicExe)
    $danceOwners = @(Get-PortOwners $dancePort $danceEntry)
    $liveOwners = @(Get-PortOwners $livePort $liveEntry)
    $musicRunning = $musicOwners.Count -gt 0
    $danceRunning = $danceOwners.Count -gt 0
    $liveRunning = $liveOwners.Count -gt 0
    if ($Qa -and -not $Stop -and -not (Test-Path -LiteralPath (Join-Path $musicHome 'data\settings.db'))) {
        throw 'Missing isolated QA music settings snapshot. Refusing to use production data.'
    }
    if ($Restart -or $Stop) {
        if ($Scope -eq 'Dance' -and $liveRunning -and $danceRunning) {
            throw 'Dance is still a dependency of the running director. Stop the director first.'
        }
        $watchers = if ($manageDirector -and -not $Qa) { @(Get-Watchers) }
        if ($manageDirector -and -not $Qa -and -not $env:LIVE_ROOM_SHORT) {
            $rooms = @($watchers | ForEach-Object {
                if ($_.CommandLine -match '--short"?\s+"?([1-9]\d{0,29})"?(?:\s|$)') { $Matches[1] }
            } | Select-Object -Unique)
            if ($rooms.Count -gt 1) { throw 'Multiple suite rooms were found. No process was stopped.' }
            if ($rooms.Count -eq 1) { $room = $rooms[0] }
        }
        if ($manageDirector -and $liveRunning) {
            $origin = "http://127.0.0.1:$livePort"
            $state = Invoke-RestMethod "$origin/api/state" -TimeoutSec 5
            # Only transient speech may be skipped while offline. The rundown is persisted,
            # and a new director never replays transient speech after a restart.
            $requireOffline = -not $Qa
            $canSkipSpeech = $Qa -or $state.douyin.status -eq 'offline'
            $allowLocalOutput = $Stop -and $canSkipSpeech
            $blocking = @(Get-DirectorShutdownBlockers $state $requireOffline $canSkipSpeech $allowLocalOutput)
            if ($blocking.Count) {
                throw ('Director is not confirmed offline and idle: ' + ($blocking -join '; ') + '.')
            }
            $speechCount = @($state.queue | Where-Object { $_ -and -not $_.planned -and $_.kind -eq 'speech' }).Count
            if ($speechCount) { Write-Host "Skipping $speechCount offline transient speech item(s); saved rundown is unchanged." }
        }
        if ($manageDance -and $danceRunning) {
            $history = Invoke-RestMethod "http://127.0.0.1:$dancePort/api/history" -TimeoutSec 5
            $active = @($history | Where-Object { $_ -and $_.status -notin @('ready','failed','unknown','interrupted','trial-draft') })
            if ($active.Count) { throw 'A dance job is active. No process was stopped.' }
        }
        if ($Stop -and $manageDirector -and $liveRunning) {
            # Recheck immediately before acting, after all dependencies passed preflight.
            $beforeStop = Invoke-RestMethod "$origin/api/state" -TimeoutSec 5
            $offline = $Qa -or $beforeStop.douyin.status -eq 'offline'
            $blocking = @(Get-DirectorShutdownBlockers $beforeStop (-not $Qa) $offline $offline)
            if ($blocking.Count) { throw ('Director is not confirmed offline and idle: ' + ($blocking -join '; ') + '.') }
            # An idle capture lease alone is not a reason to refuse a deliberate local shutdown.
            # If needed, pause the stage first so a new cue cannot start as the service exits.
            if ($beforeStop.current -or -not $beforeStop.hold) {
                Stop-OfflineStage $origin
                $staged = Invoke-RestMethod "$origin/api/state" -TimeoutSec 5
                $offline = $Qa -or $staged.douyin.status -eq 'offline'
                $blocking = @(Get-DirectorShutdownBlockers $staged (-not $Qa) $offline ($offline -and $staged.hold))
                if (-not $staged.hold -or $staged.current -or $blocking.Count) {
                    throw 'Director is not confirmed offline and idle after stopping the local stage.'
                }
                Write-Host 'Local stage stopped; saved rundown is retained.'
            }
        }
        if ($manageDirector -and $liveRunning) {
            Write-JsonAtomic (Join-Path $env:LIVE_DATA_DIR 'startup-handoff.json') @{
                mute=$state.mute; automation=$state.automation; hold=$state.hold; auto_next=$state.show.auto_next
                avatar=$state.avatar; pending_avatar=$state.swap.avatar_no; tools=$state.tools
            }
        }
        if ($manageDirector) {
            $directorDependents = @(Get-ExitDependents $liveOwners $false)
            Stop-Verified $watchers
            Stop-Verified $liveOwners
            Wait-DependentsExit $directorDependents
            if ((Get-Listeners $livePort) -or (-not $Qa -and @(Get-Watchers).Count)) {
                throw 'Director or listener did not exit; shutdown is incomplete.'
            }
            $liveRunning = $false
        }
        if ($manageDance) {
            $danceDependents = @(Get-ExitDependents $danceOwners $true)
            Stop-Verified $danceOwners
            Wait-DependentsExit $danceDependents
            if (Get-Listeners $dancePort) { throw 'Dance port is still listening; shutdown is incomplete.' }
            $danceRunning = $false
        }
        if ($Scope -eq 'All') {
            Stop-Verified $musicOwners
            if (Get-Listeners $musicPort) { throw 'Music port is still listening; shutdown is incomplete.' }
            $musicRunning = $false
        }
        if ($Stop) { Write-Host "Stopped and verified: $Scope"; return }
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
    [void](Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$dancePort/api/dance/session" -TimeoutSec 10)
    if (-not $manageDirector) { Write-Host 'Ready: dance and shared music'; return }
    $director = if (-not $liveRunning) { Start-Helper $livePy @('-B','-u',$liveEntry,'--port',[string]$livePort) 'director' $live }
    Wait-Ready "http://127.0.0.1:$livePort/api/state" 'live director' $director
    if (-not (Confirm-PortOwner $livePort $liveEntry)) { throw 'Director has no loopback listener.' }
    if (-not $Qa) {
        $watchers = @(Get-Watchers | Where-Object {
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
    if (-not $NoWindows -and -not $Qa -and $manageDirector) { Start-Process "http://127.0.0.1:$livePort/" }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
