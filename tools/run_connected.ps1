# Start a fresh CODESYS IDE simulation, run the bench against it, then stop the simulation.
# Keep a session under 40 s of bench time (three cases at most). In two longer sessions
# one request got no reply within 3 s, about 42 s after the client connected. The cause was not found.
# Example: tools\run_connected.ps1 -Python .\.venv\Scripts\python.exe -Bench '--inspect --case swap'
param([Parameter(Mandatory)][string]$Python, [string]$Bench = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force .cache | Out-Null
$log, $stop = '.cache\server18.log', '.cache\finish-trace'
foreach ($f in $log, $stop) { if (Test-Path $f) { Remove-Item -LiteralPath $f } }
$ide = 'C:\Program Files\CODESYS 3.5.22.60\CODESYS\Common\CODESYS.exe'
$session = Start-Process -FilePath $ide -ArgumentList @('--profile="CODESYS V3.5 SP22 Patch 6"', '--noUI', ('--runscript="{0}"' -f (Resolve-Path tools\trace_sim.py).Path)) -WindowStyle Hidden -PassThru
$code = 1
try {
    $until = (Get-Date).AddMinutes(4)
    while (-not ((Test-Path $log) -and (Select-String -LiteralPath $log -Pattern 'LISTENING' -Quiet))) {
        if ($session.HasExited -or (Get-Date) -gt $until) { throw 'The CODESYS simulation did not start. See .cache\server18.log' }
        Start-Sleep -Milliseconds 500
    }
    & $Python -m station.bench @($Bench -split ' ' | Where-Object { $_ })
    $code = $LASTEXITCODE
}
finally {
    Set-Content $stop 'stop'
    if (-not $session.WaitForExit(60000)) { 'CODESYS is still closing' }
    Remove-Item -LiteralPath $stop
    Get-Content $log -Tail 3
}
exit $code
