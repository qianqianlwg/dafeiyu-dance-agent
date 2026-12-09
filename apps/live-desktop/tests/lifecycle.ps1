# Contract tests: no real services are invoked or stopped.
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$homeDir = Join-Path ([IO.Path]::GetTempPath()) ('bigfish-lifecycle-' + [Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory((Join-Path $homeDir 'scripts'))
$fixtureScript = Join-Path $homeDir 'scripts\Start-LiveSuite.ps1'
Copy-Item -LiteralPath (Join-Path $project 'scripts\Start-LiveSuite.ps1') -Destination $fixtureScript
foreach ($rel in @('tools\go-music-dl\bin\music-dl.exe','.venv-dance\Scripts\python.exe','apps\live-director\.venv\Scripts\python.exe','runtime\suite-qa\go-music-dl\data\settings.db')) {
    $path = Join-Path $homeDir $rel
    [void][IO.Directory]::CreateDirectory((Split-Path -Parent $path)); [IO.File]::WriteAllText($path,'fixture')
}
function New-Fake([int]$port,[int]$id,[string]$entry,[string]$exe) {
    [pscustomobject]@{ Port=$port; ProcessId=$id; ParentProcessId=0; Name=[IO.Path]::GetFileName($exe); ExecutablePath=$exe; CommandLine=$entry; CreationDate=[DateTime]::UtcNow }
}
function Reset-Fixture {
    $global:BigFishLifecycle_owners = @{
        18830 = (New-Fake 18830 601 'web' (Join-Path $homeDir 'tools\go-music-dl\bin\music-dl.exe'))
        18831 = (New-Fake 18831 602 (Join-Path $homeDir 'scripts\serve-dance-suite.py') 'C:\fixture\python.exe')
        18832 = (New-Fake 18832 603 (Join-Path $homeDir 'apps\live-director\live.py') 'C:\fixture\python.exe')
    }
    $global:BigFishLifecycle_kills = [System.Collections.Generic.List[int]]::new(); $global:BigFishLifecycle_outputEnabled=$false; $global:BigFishLifecycle_danceActive=$false; $global:BigFishLifecycle_queue=@(); $global:BigFishLifecycle_room='offline'; $global:BigFishLifecycle_pending=0; $global:BigFishLifecycle_stageHeld=$false; $global:BigFishLifecycle_controls=0; $global:BigFishLifecycle_current=$null
}
function Get-NetTCPConnection { param($State,[int]$LocalPort,$ErrorAction)
    $row=$global:BigFishLifecycle_owners[$LocalPort]; if($row){[pscustomobject]@{LocalAddress='127.0.0.1';OwningProcess=$row.ProcessId}}
}
function Get-CimInstance { param($ClassName,[string]$Filter)
    if($Filter -match '^ProcessId=(\d+)$'){ $processId=[int]$Matches[1]; $global:BigFishLifecycle_owners.Values | Where-Object ProcessId -eq $processId }
    elseif($Filter -eq "Name='python.exe'"){ $global:BigFishLifecycle_owners.Values | Where-Object Name -eq 'python.exe' }
}
function Get-Process { param([int]$Id,$ErrorAction)
    $row=$global:BigFishLifecycle_owners.Values|Where-Object ProcessId -eq $Id
    if(-not $row){return}
    $item=[pscustomobject]@{Handle=1;HasExited=$false;FixtureId=$Id;FixturePort=$row.Port}
    $item | Add-Member ScriptMethod Kill { $global:BigFishLifecycle_kills.Add($this.FixtureId); $global:BigFishLifecycle_owners.Remove($this.FixturePort); $this.HasExited=$true }
    $item | Add-Member ScriptMethod WaitForExit { param($Milliseconds) return $true }
    return $item
}
function Invoke-RestMethod { param([string]$Uri,$TimeoutSec,$Method,$ContentType,$Headers,$Body)
    if ($Uri.EndsWith('/api/session')) { return @{token='fixture-only'} }
    if ($Uri.EndsWith('/api/control')) {
        if ($Method -ne 'Post' -or $Headers['X-Live-Key'] -ne 'fixture-only' -or $Headers.Origin -ne 'http://127.0.0.1:18832' -or ($Body | ConvertFrom-Json).action -ne 'stop') { throw 'Invalid local stage stop' }
        $global:BigFishLifecycle_controls++
        $global:BigFishLifecycle_stageHeld=$true
        $global:BigFishLifecycle_current=$null
        return @{status='ok'}
    }
    if ($Uri.EndsWith('/api/state')) { return @{output=$global:BigFishLifecycle_outputEnabled; current=$global:BigFishLifecycle_current; hold=$global:BigFishLifecycle_stageHeld; busy=$false; pending=$global:BigFishLifecycle_pending; douyin=@{status=$global:BigFishLifecycle_room}; show=@{auto_next=$true}; queue=$global:BigFishLifecycle_queue} }
    if ($Uri.EndsWith('/api/history')) { if($global:BigFishLifecycle_danceActive){return @(@{status='choreographing'})} return @(@{status='ready'}) }
    throw "Unexpected fixture request: $Uri"
}
function Invoke-WebRequest { param([string]$Uri,[switch]$UseBasicParsing,$TimeoutSec)
    return [pscustomobject]@{StatusCode=200;RawContentStream=[IO.MemoryStream]::new([byte[]](123,125))}
}
function Start-Process { param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if($ArgumentList -notmatch 'apps\\live-director\\live\.py'){throw 'Unexpected process start in fixture'}
    $global:BigFishLifecycle_owners[18832]=New-Fake 18832 706 (Join-Path $homeDir 'apps\live-director\live.py') 'C:\fixture\python.exe'
    return [pscustomobject]@{HasExited=$false}
}
function Require-Blocked([string]$scope,[string]$reason,[switch]$Restart) {
    try {
        if ($Restart) { & $fixtureScript -Qa -NoWindows -Restart -Scope $scope }
        else { & $fixtureScript -Qa -NoWindows -Stop -Scope $scope }
        throw 'Expected rejection'
    }
    catch { if($_.Exception.Message -notlike "*$reason*"){throw} }
    if ($global:BigFishLifecycle_kills.Count -or $global:BigFishLifecycle_controls) { throw 'Blocked operation stopped a process or paused the stage' }
}
Reset-Fixture
Require-Blocked 'Dance' 'still a dependency'
$global:BigFishLifecycle_outputEnabled=$true; Require-Blocked 'Director' 'capture is still enabled' -Restart
Reset-Fixture
$global:BigFishLifecycle_room='live'; $global:BigFishLifecycle_outputEnabled=$true; Require-Blocked 'Director' 'room is live'
Reset-Fixture
$global:BigFishLifecycle_pending=1; Require-Blocked 'Director' 'unfinished dispatch work'
Reset-Fixture
$global:BigFishLifecycle_queue=@(@{kind='dance'}); Require-Blocked 'Director' 'unresolved transient program'
Reset-Fixture
$global:BigFishLifecycle_danceActive=$true; $global:BigFishLifecycle_outputEnabled=$true; Require-Blocked 'All' 'dance job is active'
Reset-Fixture
$global:BigFishLifecycle_owners[18831].CommandLine='foreign service'; Require-Blocked 'All' 'outside this suite'
Reset-Fixture
& $fixtureScript -Qa -NoWindows -Restart -Scope Director
if (($global:BigFishLifecycle_kills -join ',') -ne '603' -or $global:BigFishLifecycle_owners[18832].ProcessId -ne 706 -or $global:BigFishLifecycle_owners[18831].ProcessId -ne 602 -or $global:BigFishLifecycle_owners[18830].ProcessId -ne 601) { throw 'Director restart touched its upstreams or failed to replace it' }
Reset-Fixture
$global:BigFishLifecycle_queue=@(@{kind='speech'},@{kind='dance';planned=$true})
$global:BigFishLifecycle_outputEnabled=$true
$global:BigFishLifecycle_current=@{title='offline rehearsal'}
& $fixtureScript -Qa -NoWindows -Stop -Scope All
if (($global:BigFishLifecycle_kills -join ',') -ne '603,602,601' -or $global:BigFishLifecycle_owners.Count -ne 0) { throw 'Full stop did not release every owned listener in order' }
if ($global:BigFishLifecycle_controls -ne 1) { throw 'Expected exactly one authenticated local pause before stopping the services' }
$handoff = Get-Content -LiteralPath (Join-Path $homeDir 'runtime\suite-qa\live-director\startup-handoff.json') | ConvertFrom-Json
if ($handoff.hold) { throw 'Temporary shutdown pause must not be restored on start' }
Reset-Fixture
$global:BigFishLifecycle_outputEnabled=$true; $global:BigFishLifecycle_stageHeld=$true
& $fixtureScript -Qa -NoWindows -Stop -Scope Director
if ($global:BigFishLifecycle_controls -or ($global:BigFishLifecycle_kills -join ',') -ne '603') { throw 'An already held stage with a passive capture must not prevent shutdown' }
Write-Host 'PASS: live, active-job, shared-dependency and foreign-port guards; restart remains conservative; one-step offline shutdown with active, idle, or already held capture.'
