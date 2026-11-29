<#
.SYNOPSIS
  Day 8 (Lab 22): start Garnet, Microsoft's open-source Redis-compatible server, on 127.0.0.1:6379.

.DESCRIPTION
  Runs the Garnet that setup\setup-windows.ps1 installed (in %LOCALAPPDATA%\Programs\garnet), in THIS terminal.
  Leave the terminal open while you do Lab 22: closing it (or Ctrl+C) stops Garnet, and everything in it is lost,
  because Garnet keeps the data in memory only (as it's started here).

  It listens on 127.0.0.1 only: nothing outside this VM can reach it.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\day8\start-garnet.ps1
#>
param([int]$Port = 6379)
$ErrorActionPreference = "Stop"

$exe = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Programs\garnet") -Recurse -Filter "GarnetServer.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1
if (-not $exe) {
    Write-Host "Garnet isn't installed yet. In the labs repository window run:" -ForegroundColor Yellow
    Write-Host "  powershell -ExecutionPolicy Bypass -File .\setup\setup-windows.ps1" -ForegroundColor Cyan
    exit 1
}

# Garnet runs on .NET 10: use the per-user runtime that setup installed, if there is one (otherwise the machine-wide .NET)
$dotnet = Join-Path $env:LOCALAPPDATA "Programs\dotnet10"
if (Test-Path (Join-Path $dotnet "dotnet.exe")) { $env:DOTNET_ROOT = $dotnet }

$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    Write-Host "Something is already listening on port ${Port}: probably Garnet, started in another terminal." -ForegroundColor Yellow
    Write-Host "Check it from the KaveriAsk window with:  python -m kaveriask ping"
    exit 0
}

Write-Host "Starting Garnet on 127.0.0.1:$Port. LEAVE THIS TERMINAL OPEN. Ctrl+C stops Garnet (its data is in memory only)." -ForegroundColor Green
& $exe.FullName --bind 127.0.0.1 --port $Port --memory 256m --index 16m
