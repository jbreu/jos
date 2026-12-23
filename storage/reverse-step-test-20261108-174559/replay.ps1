param([int]$GdbPort = 1234)
$recordedArgs = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'replay-command.json') -Raw | ConvertFrom-Json)
$launchArgs = @()
for ($argIndex = 1; $argIndex -lt $recordedArgs.Count; $argIndex++) {
    switch ($recordedArgs[$argIndex]) {
        '-display' { $argIndex++; continue }
        '-qmp' { $argIndex++; continue }
        '-monitor' { $launchArgs += @('-monitor', 'stdio'); $argIndex++; continue }
        '-gdb' { $launchArgs += @('-gdb', "tcp:127.0.0.1:$GdbPort"); $argIndex++; continue }
        default { $launchArgs += [string]$recordedArgs[$argIndex] }
    }
}
& qemu-system-x86_64 @launchArgs
exit $LASTEXITCODE
