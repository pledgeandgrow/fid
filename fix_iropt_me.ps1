$content = [System.IO.File]::ReadAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd')
$start = $content.IndexOf('fn ime_vec_loop_try(f: &mut IrFunction, latch: i64, header: i64, cond: i64, fall: i64) -> bool {')
if ($start -ge 0) {
    $end = $content.IndexOf('/// OP26: SLP', $start)
    if ($end -ge 0) {
        $newFunc = 'fn ime_vec_loop_try(f: &mut IrFunction, latch: i64, header: i64, cond: i64, fall: i64) -> bool {`n    var _ = latch;`n    var _ = header;`n    var _ = cond;`n    var _ = fall;`n    return false;`n}/// OP26: SLP (Superword Level Parallelism) vectorization (opt-in'
        $newContent = $content.Substring(0, $start) + $newFunc + $content.Substring($end)
        [System.IO.File]::WriteAllText('C:\Users\pledg\png\fid\p-lang\compiler\iropt_me.fd', $newContent)
        Write-Host 'Done!'
    } else {
        Write-Host 'SLP comment not found'
    }
} else {
    Write-Host 'Function not found'
}