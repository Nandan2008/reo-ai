# Build Reo-Setup.exe: one file someone can double-click to install reo.
#
#   powershell -ExecutionPolicy Bypass -File scripts\build-setup.ps1
#
# It wraps install.ps1 with IExpress, which comes with Windows, so nothing has to be downloaded to build it.
# When run, the exe unpacks install.ps1 to a temporary folder and starts it: install.ps1 then fetches reo from
# GitHub into Desktop\reo (or uses the copy already there), builds its environment, and adds reo to the Start
# menu and to Apps & features. The exe lands in build\Reo-Setup.exe, which is not committed.

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root 'build'
$stage = Join-Path $out 'stage'
New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item (Join-Path $root 'install.ps1') $stage -Force
$target = Join-Path $out 'Reo-Setup.exe'

$sed = @"
[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=1
HideExtractAnimation=1
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=
DisplayLicense=
FinishMessage=
TargetName=$target
FriendlyName=Reo setup
AppLaunched=powershell.exe -NoProfile -ExecutionPolicy Bypass -File install.ps1
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
SourceFiles=SourceFiles
[Strings]
FILE0="install.ps1"
[SourceFiles]
SourceFiles0=$stage\
[SourceFiles0]
%FILE0%=
"@
$sedPath = Join-Path $out 'reo-setup.sed'
Set-Content -Path $sedPath -Value $sed -Encoding ASCII
Remove-Item $target -ErrorAction SilentlyContinue
& "$env:WINDIR\System32\iexpress.exe" /N /Q $sedPath | Out-Null
# IExpress returns before it has finished writing; wait for the file.
for ($i = 0; $i -lt 60 -and -not (Test-Path $target); $i++) { Start-Sleep -Milliseconds 500 }
if (-not (Test-Path $target)) { throw "IExpress did not make $target" }
Write-Host "Built $target ($([math]::Round((Get-Item $target).Length / 1KB)) KB)"
