# Chocolatey install: silent NSIS install, same switches as winget.
$exe = "$PSScriptRoot\Fid-Setup-0.8.9-unstable.1.exe"
$pp = Start-Process -FilePath $exe -ArgumentList '/S' -Wait -PassThru
if ($pp.ExitCode -ne 0) { throw "Fid installer exited with code $($pp.ExitCode)" }
