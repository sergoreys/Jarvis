param([switch]$Upgrade,[switch]$Quiet,[switch]$Full,[switch]$Diagnostic)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
Start-Transcript -Path (Join-Path $PSScriptRoot 'setup.log') -Append | Out-Null
function Invoke-Checked($exe, [string[]]$arguments) {
    $ErrorActionPreference = 'Continue'
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $exe $arguments" }
}
function Test-Python($exe, [string[]]$prefix) {
    try {
        # Native stderr is not a terminating PowerShell error during probing.
        $ErrorActionPreference = 'Continue'
        & $exe @prefix -c 'import sys,struct,venv; sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,12) and struct.calcsize(chr(80))==8 else 1)' 2>&1 | ForEach-Object { Write-Host $_ }
        $ok = ($LASTEXITCODE -eq 0)
        Write-Host "Python probe: $exe $prefix => $ok"
        return $ok
    } catch { Write-Host "Python probe failed: $exe : $_"; return $false }
}
function Find-Python {
    $paths = @()
    if ($env:NEXUS_PYTHON) { $paths += $env:NEXUS_PYTHON }
    foreach ($root in @('HKCU:\Software\Python','HKLM:\Software\Python','HKLM:\Software\WOW6432Node\Python')) {
        foreach ($company in @(Get-ChildItem -LiteralPath $root -ErrorAction SilentlyContinue)) {
            foreach ($tag in @(Get-ChildItem -LiteralPath $company.PSPath -ErrorAction SilentlyContinue)) {
                $key = Get-Item -LiteralPath ($tag.PSPath + '\InstallPath') -ErrorAction SilentlyContinue
                if ($key) {
                    $exe = $key.GetValue('ExecutablePath')
                    if ($exe) { $paths += $exe }
                    $dir = $key.GetValue('')
                    if ($dir) { $paths += (Join-Path $dir 'python.exe') }
                }
            }
        }
    }
    $paths += @("$env:LOCALAPPDATA\Programs\Python\Python311\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python311\python.exe", "$env:ProgramFiles\Python312\python.exe", "$env:SystemDrive\Python311\python.exe", "$env:SystemDrive\Python312\python.exe")
    foreach ($scope in @('Machine','User')) {
        $fresh = [Environment]::GetEnvironmentVariable('Path',$scope)
        foreach ($dir in ($fresh -split ';')) {
            if ($dir -and $dir -notlike '*WindowsApps*') { $paths += (Join-Path ([Environment]::ExpandEnvironmentVariables($dir.Trim('"'))) 'python.exe') }
        }
    }
    foreach ($cmd in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        if ($cmd.Source -notlike '*WindowsApps*') { $paths += $cmd.Source }
    }
    foreach ($path in ($paths | Select-Object -Unique)) {
        if ($path -and (Test-Path -LiteralPath $path -PathType Leaf) -and (Test-Python $path @())) { return @{exe=$path; prefix=@()} }
    }
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        foreach ($v in @('-3.11','-3.12')) {
            if (Test-Python 'py.exe' @($v)) { return @{exe='py.exe'; prefix=@($v)} }
        }
    }
    return $null
}
function Wait-Python {
    for ($i=0; $i -lt 6; $i++) {
        $found = Find-Python
        if ($found) { return $found }
        Start-Sleep -Seconds 2
    }
    return $null
}

try {
    $venv = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (!(Test-Path $venv) -or !(Test-Python $venv @())) {
        $base = Find-Python
        if (!$base) {
            Write-Host 'Installing Python 3.11 x64...'
            if (Get-Command winget.exe -ErrorAction SilentlyContinue) {
                & winget.exe install --id Python.Python.3.11 --exact --source winget --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
                $base = Wait-Python
            }
            if (!$base) {
                $installer = Join-Path $env:TEMP ('nexus-python-' + [guid]::NewGuid() + '.exe')
                try {
                    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                    Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' -OutFile $installer
                    $sig = Get-AuthenticodeSignature -FilePath $installer
                    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Python installer signature verification failed.' }
                    $proc = Start-Process -FilePath $installer -ArgumentList '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_pip=1 Include_tcltk=1 Include_test=0' -Wait -PassThru
                    if ($proc.ExitCode -ne 0) { throw "Python installer exit code: $($proc.ExitCode)" }
                } finally { Remove-Item -LiteralPath $installer -Force -ErrorAction SilentlyContinue }
                $base = Wait-Python
            }
        }
        if (!$base) { throw 'Compatible Python not found. See Python probe diagnostics above. Set NEXUS_PYTHON to the full python.exe path and retry.' }
        if (Test-Path '.venv') { Rename-Item -LiteralPath '.venv' -NewName ('.venv.old-' + [guid]::NewGuid()) }
        Invoke-Checked $base.exe ($base.prefix + @('-m','venv','.venv'))
    } else { Write-Host 'Compatible virtual environment already exists. Skipping Python installation.' }
    $env:PIP_CACHE_DIR = Join-Path $env:LOCALAPPDATA 'NEXUS-BuildCache\pip'
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
    $fingerprint = (Get-FileHash requirements.txt -Algorithm SHA256).Hash
    $marker = '.venv\nexus-ready'
    $checkImports = 'import PySide6.QtWidgets, PySide6.QtGui, PySide6.QtCore, torch, vosk, sounddevice, pyttsx3, psutil, pypdf, docx, openpyxl, pynvml, PIL, pytesseract, PyInstaller'
    $dependenciesReady = $false
    if (!$Full -and !$Upgrade -and (Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $fingerprint)) {
        try {
            Invoke-Checked $venv @('-m','pip','check')
            Invoke-Checked $venv @('-c',$checkImports)
            $dependenciesReady = $true
        } catch { Write-Host "Dependency validation failed; repairing: $_" }
    }
    if (!$dependenciesReady) {
    Remove-Item $marker -ErrorAction SilentlyContinue
    Invoke-Checked $venv @('-m','ensurepip')
    $argsPip = @('-m','pip','install','-r','requirements.txt')
    if ($Upgrade) { $argsPip += @('--upgrade','--upgrade-strategy','only-if-needed') }
    $installed = $false
    for ($attempt=1; $attempt -le 3; $attempt++) {
        try {
            Write-Host "Dependency installation attempt $attempt of 3"
            $retryArgs = @('--retries','5','--timeout','180')
            if ($attempt -gt 1) { $retryArgs += '--no-cache-dir' }
            Invoke-Checked $venv ($argsPip + $retryArgs)
            $installed = $true
            break
        } catch {
            Write-Host "Dependency installation failed: $_"
            if ($attempt -lt 3) { Start-Sleep -Seconds 5 }
        }
    }
    if (!$installed) { throw 'Dependency installation failed after three attempts. See setup.log.' }
    try { Invoke-Checked $venv @('-m','nexus.hardware','--install') } catch { Write-Host "Optional acceleration unavailable: $_" }
    Invoke-Checked $venv @('-m','pip','check')
    Invoke-Checked $venv @('-c','import PySide6.QtWidgets, PySide6.QtGui, PySide6.QtCore, torch, vosk, sounddevice, pyttsx3, psutil, pypdf, docx, openpyxl, pynvml, PIL, pytesseract, PyInstaller')
    }
    Set-Content -LiteralPath $marker -Value $fingerprint -Encoding ASCII
    Write-Host 'Checking application source and Qt interface (not dependency repair).'
    Invoke-Checked $venv @('-c','import nexus.qt_ui')
    foreach ($dir in @('data','checkpoints')) { if (!(Test-Path $dir)) { New-Item -ItemType Directory $dir | Out-Null } }
    Invoke-Checked $venv @('-m','unittest','tests.test_live_learning','tests.test_training_cancel','tests.test_intelligence_profiles','tests.test_sft','tests.test_teacher_engine','tests.test_internet_engine','tests.test_evaluation_engine','tests.test_evolution_engine','tests.test_alice_scheduler','tests.test_selective_learning','tests.test_browser_stability','tests.test_token_pipeline')
    Invoke-Checked $venv @('-m','nexus.qt_smoke')
    # Voice model is optional; do not block text mode on network failure.
    # Voice downloads are managed in the GUI.
    if ($Diagnostic) { Invoke-Checked $venv @('-m','nexus.hardware') }
    Write-Host 'Setup complete. Run BUILD_INSTALLER.bat to package the application.'
    $rc=0
} catch { Write-Host "Setup failed: $_"; $rc=1 }
finally { Stop-Transcript | Out-Null }
exit $rc
