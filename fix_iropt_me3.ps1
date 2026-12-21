$content = [System.IO.File]::ReadAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd')
# Replace literal backtick-n (two chars: backtick + n) with actual newline
# In PowerShell double-quoted strings, `n is a newline escape.
# To match literal backtick+n, we escape the backtick: ``n
$content = $content -replace "`n", "`n"
[System.IO.File]::WriteAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd', $content)
Write-Host 'Done!'