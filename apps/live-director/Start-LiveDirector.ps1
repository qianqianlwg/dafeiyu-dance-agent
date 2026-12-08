param([switch]$NoWindows)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot '..\..\scripts\Start-LiveSuite.ps1') -NoWindows:$NoWindows
