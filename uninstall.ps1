# reo - take reo out of Windows.
#
# Removes the Start menu entry, the start-at-sign-in entry and the Apps & features entry, and stops reo if it is
# running. Your reo folder, its memory and your saved chats are left where they are: delete the folder yourself
# if you want them gone too.

$ErrorActionPreference = 'Continue'
$Home_ = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }

Write-Host ""
Write-Host "  Removing reo from Windows" -ForegroundColor White
Write-Host ""

# Stop reo if it is running from this folder.
$mine = Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe' OR Name = 'python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like '*reo.core*' -and $_.ExecutablePath -like "$Home_*" }
foreach ($p in $mine) {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "    stopped reo (process $($p.ProcessId))" -ForegroundColor DarkGray
}

$links = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Reo.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Startup')) 'reo.lnk')
)
foreach ($link in $links) {
    if (Test-Path $link) { Remove-Item $link -Force; Write-Host "    removed $link" -ForegroundColor Green }
}

$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Reo'
if (Test-Path $key) { Remove-Item $key -Recurse -Force; Write-Host "    removed the Apps & features entry" -ForegroundColor Green }

Write-Host ""
Write-Host "  Done. Your reo folder is still at $Home_" -ForegroundColor White
Write-Host "  Delete it yourself if you want your memory and chats gone too." -ForegroundColor DarkGray
Write-Host ""
if ($Host.Name -eq 'ConsoleHost') { Write-Host "  Press Enter to close." -ForegroundColor DarkGray; [void](Read-Host) }
