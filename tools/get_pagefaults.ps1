<# Reads PLC page-fault events from the Windows Application log.
   Usage:
     powershell -NoProfile -ExecutionPolicy Bypass -File tools/get_pagefaults.ps1 [-Minutes 15] [-Since "2026-11-25T15:23:08"] #>
param(
  [int]$Minutes = 15,
  [string]$Since = ''
)
$ErrorActionPreference = 'SilentlyContinue'
if ($Since) {
  $startTime = [DateTime]::Parse($Since)
  $scope = "since $Since"
} else {
  $startTime = (Get-Date).AddMinutes(-$Minutes)
  $scope = "in last $Minutes min"
}
$evs = Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$startTime} -MaxEvents 3000
$found = 0
foreach ($e in $evs) {
  if ($e.Message -match 'Page Fault|Exception Code') {
    # Ignore unrelated IDE/GUI crashes (e.g. .NET exceptions in TcXaeShell.exe)
    if ($e.Message -match 'Faulting application name:\s*TcXaeShell\.exe') { continue }
    $found++
    Write-Output ($e.TimeCreated.ToString('HH:mm:ss') + ' ' + ($e.Message -replace "`r`n",' '))
  }
}
if ($found -eq 0) { Write-Output "PAGEFAULTS: none $scope" } else { Write-Output "PAGEFAULTS: $found $scope" }
