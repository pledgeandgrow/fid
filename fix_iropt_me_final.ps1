$content = [System.IO.File]::ReadAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd')
# Replace literal backtick-n with newline
$content = $content -replace "`n", "`n"
[System.IO.File]::WriteAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd', $content)
Write-Host 'Done!'