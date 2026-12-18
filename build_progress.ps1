param([switch]$WithVoice, [switch]$NeuralVoice, [switch]$ExeOnly, [ValidateSet('Fast','Smart','Full','Diagnostic','ClearCache')][string]$Mode='Smart')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$clock = [Diagnostics.Stopwatch]::StartNew()
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$log = Join-Path $PSScriptRoot "build_${stamp}_$PID.log"
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$env:PIP_PROGRESS_BAR = 'off'
function Log([string]$message) {
    $line = '[{0:HH:mm:ss}] {1}' -f (Get-Date), $message
    Add-Content -LiteralPath $log -Value $line -Encoding UTF8

}
$historyPath = Join-Path $PSScriptRoot ("build_duration_{0}_{1}.json" -f $Mode,$ExeOnly)
$expected = switch ($Mode) { 'Fast' { 300.0 } 'Smart' { 600.0 } default { 1800.0 } }
try { $old = Get-Content -LiteralPath $historyPath -Raw | ConvertFrom-Json; $expected = [double]$old.seconds } catch {}
function Progress([int]$percent, [string]$stage) {
    $script:lastPercent = $percent
    $bar = ('#' * [int][Math]::Floor($percent / 5)).PadRight(20, '-')
    $remaining = [Math]::Max(0, $expected - $clock.Elapsed.TotalSeconds)
    if ($percent -eq 100) { $remaining = 0 }
    $script:stage = $stage
    $script:stageStart = $clock.Elapsed.TotalSeconds
    $line = '[{0}] {1,3}% | {2} | elapsed {3} | ETA ~{4}' -f $bar,$percent,$stage,$clock.Elapsed.ToString('hh\:mm\:ss'),([TimeSpan]::FromSeconds($remaining)).ToString('hh\:mm\:ss')
    Log $line
    Write-Host $line
}
function Run([string]$exe, [string[]]$arguments) {
    Log "RUN: $exe $($arguments -join ' ')"
    # Keep the native command and its output pipeline in a background job.
    $job = Start-Job -ArgumentList $exe, (ConvertTo-Json -InputObject @($arguments) -Compress), $PSScriptRoot -ScriptBlock {
        param($program, $argvBox, $directory)
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
        $OutputEncoding = [Console]::OutputEncoding
        $env:PYTHONIOENCODING = 'utf-8'
        Set-Location -LiteralPath $directory
        $ErrorActionPreference = 'Continue'
        $argv = @(ConvertFrom-Json -InputObject $argvBox)
        & $program @argv 2>&1 | ForEach-Object { [string]$_ }
        [pscustomobject]@{ NexusExitCode = $LASTEXITCODE }
    }
    $code = $null
    $lastBeat = -5.0
    try {
        do {
            foreach ($item in @(Receive-Job -Job $job -ErrorAction Continue)) {
                if ($null -ne $item.PSObject.Properties['NexusExitCode']) { $code = $item.NexusExitCode }
                else { Log ([string]$item) }
            }
            $elapsed = $clock.Elapsed.TotalSeconds
            if ($elapsed - $lastBeat -ge 5) {
                $lastBeat = $elapsed
                $bar = ('#' * [int][Math]::Floor($script:lastPercent / 5)).PadRight(20, '-')
                $remaining = $expected - $elapsed
                $eta = if ($remaining -gt 0) { '~' + ([TimeSpan]::FromSeconds($remaining)).ToString('hh\:mm\:ss') } else { 'unknown (estimate exceeded)' }
                Write-Host ('[{0}] {1,3}% | {2} | elapsed {3} | ETA {4} | running' -f $bar,$script:lastPercent,$script:stage,$clock.Elapsed.ToString('hh\:mm\:ss'),$eta)
            }
            if ($job.State -notin @('Running','NotStarted')) { break }
            Start-Sleep -Milliseconds 500
        } while ($true)
        foreach ($item in @(Receive-Job -Job $job -ErrorAction Continue)) {
            if ($null -ne $item.PSObject.Properties['NexusExitCode']) { $code = $item.NexusExitCode }
            else { Log ([string]$item) }
        }
        if ($job.State -ne 'Completed' -or $null -eq $code -or $code -ne 0) { throw "Command failed ($code, $($job.State)): $exe" }
    } finally { Remove-Job -Job $job -Force -ErrorAction SilentlyContinue }
}
function Find-Inno {
    $paths = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
    foreach ($p in $paths) { if (Test-Path -LiteralPath $p -PathType Leaf) { return $p } }
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
}
try {
    if ($Mode -eq 'ClearCache') {
        foreach ($path in @('build', (Join-Path $env:LOCALAPPDATA 'NEXUS-BuildCache\pip'))) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force }
        }
        Write-Host 'Build caches cleared. Environment and user data preserved.'
        exit 0
    }
    $output = $null
    $previousInstaller = $null
    Progress 0 "Starting $Mode build"
    Log "Log file: $log"
    Progress 5 'Checking Python and installing dependencies'
    $setupArgs = @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $PSScriptRoot 'setup.ps1'),'-Quiet')
    if ($Mode -eq 'Full') { $setupArgs += '-Full' }
    if ($Mode -eq 'Diagnostic') { $setupArgs += '-Diagnostic' }
    Run 'powershell.exe' $setupArgs
    if ($Mode -eq 'Diagnostic') { Progress 100 'DIAGNOSTICS COMPLETE'; exit 0 }
    if ($NeuralVoice) {
        Progress 25 'Installing neural voice dependencies'
        $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
        Run $python @('-m','pip','install','-r','requirements_neural_voice.txt','piper-tts>=1.3,<2','--retries','5','--timeout','180')
        Run $python @('-m','pip','check')
        Run $python @('-c','import faster_whisper, silero_vad, sounddevice; from piper import PiperVoice, SynthesisConfig')
        Progress 30 'Running full regression suite'
        Run $python @('-m','unittest','discover','-s','tests','-q')
    }
    Progress 35 'Dependencies ready; building application' 
    $argsBuild = @('build_standalone.py')
    if ($WithVoice) { $argsBuild += '--with-voice' }
    if ($NeuralVoice) { $argsBuild += '--neural-voice' }
    if ($Mode -eq 'Full') { $argsBuild += '--clean' }
    Run (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') $argsBuild
    $app = Join-Path $PSScriptRoot 'dist\JARVIS AI Studio\JARVIS AI Studio.exe'
    if (!(Test-Path -LiteralPath $app -PathType Leaf)) { throw 'Application executable missing' }
    Progress 75 'Application built'
    if (!$ExeOnly) {
        Progress 80 'Checking Inno Setup'
        $iscc = Find-Inno
        if (!$iscc) {
            Run 'winget.exe' @('install','--id','JRSoftware.InnoSetup','--exact','--source','winget','--accept-package-agreements','--accept-source-agreements','--disable-interactivity')
            $iscc = Find-Inno
        }
        if (!$iscc) { throw 'Inno Setup compiler not found' }
        Progress 85 'Compiling installer'
        $output = Join-Path $PSScriptRoot 'release\JARVIS_AI_Studio_Setup.exe'
        if (Test-Path -LiteralPath $output) {
            $backup = $output + '.' + $stamp + '.bak'
            Move-Item -LiteralPath $output -Destination $backup
            $previousInstaller = $backup
        }
        $innoArgs = @('installer.iss')
        if ($Mode -eq 'Fast') { $innoArgs += '/DFastCompression=1' }
        Run $iscc $innoArgs
    } else { $output = $app }
    Progress 98 'Verifying output'
    $file = Get-Item -LiteralPath $output
    if ($file.Length -le 0) { throw 'Empty output file' }
    $stream = [IO.File]::OpenRead($output)
    try { if ($stream.ReadByte() -ne 77 -or $stream.ReadByte() -ne 90) { throw 'Output is not an MZ executable' } } finally { $stream.Dispose() }
    $hash = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash
    Set-Content -LiteralPath ($output + '.sha256') -Value $hash -Encoding ASCII
    Log "SHA256: $hash"
    Log "Output: $output ($($file.Length) bytes)"
    Progress 100 'BUILD SUCCESS'
    if (!$ExeOnly) { try { @{seconds=$clock.Elapsed.TotalSeconds} | ConvertTo-Json | Set-Content -LiteralPath $historyPath -Encoding UTF8 } catch { Log "Cannot save duration: $_" } }
    exit 0
} catch {
    if ($previousInstaller -and (Test-Path -LiteralPath $previousInstaller)) {
        try {
            if (Test-Path -LiteralPath $output) { Remove-Item -LiteralPath $output -Force }
            Move-Item -LiteralPath $previousInstaller -Destination $output
            $restoredHash = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash
            Set-Content -LiteralPath ($output + '.sha256') -Value $restoredHash -Encoding ASCII
            Log 'Previous installer restored; current build failed.'
        } catch { Log "Restore failed: $_; backup: $previousInstaller" }
    }
    Log "BUILD FAILED at $script:lastPercent%: $_"
    Log "See log: $log"
    Write-Host "BUILD FAILED at $script:lastPercent%. See $log"
    exit 1
}
