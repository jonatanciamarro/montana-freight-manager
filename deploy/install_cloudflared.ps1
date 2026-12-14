# Instala o cloudflared (tunel HTTPS) em deploy/bin
$ErrorActionPreference = "Stop"
$dir = Join-Path $PSScriptRoot "bin"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$target = Join-Path $dir "cloudflared.exe"
if (Test-Path $target) {
    Write-Host "cloudflared ja existe: $target"
    & $target --version
    exit 0
}
$url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
Write-Host "Baixando $url ..."
Invoke-WebRequest -Uri $url -OutFile $target
& $target --version
