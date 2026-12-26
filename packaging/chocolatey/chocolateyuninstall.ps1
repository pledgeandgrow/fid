# Chocolatey uninstall: NSIS uninstaller, silent.
$un = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
     'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
  Where-Object { $_.DisplayName -like 'Fid*' } | Select-Object -First 1
if ($un -and $un.UninstallString) {
  $cmd = $un.UninstallString -replace '"', ''
  Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "$cmd /S" -Wait
}
