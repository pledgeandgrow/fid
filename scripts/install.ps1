# Fid installer for Windows x64 and ARM64.
#
#   irm https://fid-lang.org/install.ps1 | iex
#
# Options (environment variables):
#   $env:FID_VERSION      release tag to install (default: latest GitHub release)
#   $env:FID_INSTALL_DIR  install directory (default: the installer's own choice)
#   -WhatIf               print what would happen, change nothing
param([switch]$WhatIf)

$ErrorActionPreference = 'Stop'
$Repo   = 'pledgeandgrow/fid'
$Base   = "https://github.com/$Repo/releases/download"
$Api    = "https://api.github.com/repos/$Repo/releases/latest"

function Say($msg) { Write-Host $msg }
function Die($msg) { Write-Host "install.ps1: $msg" -ForegroundColor Red; exit 1 }

# --- platform ---------------------------------------------------------------

$arch = $env:PROCESSOR_ARCHITECTURE
switch ($arch) {
  'AMD64' { $asset = 'Fid-Setup' }
  'ARM64' { $asset = 'Fid-Setup-ARM64' }
  default { Die "unsupported architecture '$arch'" }
}

# --- version ---------------------------------------------------------------

if ($env:FID_VERSION) {
  $tag = $env:FID_VERSION
  if (-not $tag.StartsWith('v')) { $tag = "v$tag" }
} else {
  try {
    $rel = Invoke-RestMethod -Uri $Api -Headers @{ 'User-Agent' = 'fid-install' }
    $tag = $rel.tag_name
  } catch {
    Die "could not resolve the latest release; set `$env:FID_VERSION"
  }
}
Say "Fid $tag ($asset)"

# --- download ---------------------------------------------------------------

$tmp = Join-Path $env:TEMP ("fid-install-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
  $baseUrl = "$Base/$tag"
  $sums = Join-Path $tmp 'SHA256SUMS'
  $exe  = Join-Path $tmp "$asset-$tag.exe"
  Invoke-WebRequest -Uri "$baseUrl/SHA256SUMS" -OutFile $sums -UseBasicParsing `
    -ErrorAction Stop
  Invoke-WebRequest -Uri "$baseUrl/$asset-$tag.exe" -OutFile $exe -UseBasicParsing `
    -ErrorAction Stop

  # --- verify ---------------------------------------------------------------

  $name = "$asset-$tag.exe"
  $expected = (Get-Content $sums |
    Where-Object { $_ -match "\s+$([regex]::Escape($name))\s*$" } |
    Select-Object -First 1) -replace '^\s*', '' -split '\s+' | Select-Object -First 1
  if (-not $expected) { Die "$name not listed in SHA256SUMS" }
  $actual = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
  if ($actual -ne $expected.ToLower()) { Die "checksum mismatch for $name" }
  Say "checksum ok"

  if ($WhatIf) { Say "would run: $exe /S"; exit 0 }

  # --- install --------------------------------------------------------------

  # NSIS silent install; /D must be the last argument and unquoted.
  $argList = @('/S')
  if ($env:FID_INSTALL_DIR) {
    $argList += "/D=$($env:FID_INSTALL_DIR)"
  }
  $p = Start-Process -FilePath $exe -ArgumentList $argList -Wait -PassThru
  if ($p.ExitCode -ne 0) { Die "installer exited with code $($p.ExitCode)" }

  Say ""
  Say "Installed. Open a new terminal, then try:  fid run hello.fd"
} finally {
  Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
