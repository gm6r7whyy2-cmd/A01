$ErrorActionPreference = 'Stop'
$systemModules = Join-Path $PSHOME 'Modules'
$env:PSModulePath = $systemModules + [IO.Path]::PathSeparator + $env:PSModulePath
Import-Module (Join-Path $systemModules 'Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1')
$profilePath = $env:HERMES_HOME
if (-not $profilePath) { throw 'Hermes instance path is missing.' }
$command = Join-Path $profilePath 'bin\hermes.exe'
$ref = 'bf0203a794a07aac3ff764972ab9087baa4e4f4e'
$source = Join-Path $profilePath 'hermes-agent'
$bin = Join-Path $profilePath 'bin'
$setupFile = Join-Path ([IO.Path]::GetTempPath()) ('yordamchi-ai-' + [guid]::NewGuid() + '.ps1')
try {
    Write-Output 'A01_SETUP start installer'
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 90 "https://raw.githubusercontent.com/NousResearch/hermes-agent/$ref/scripts/install.ps1" -OutFile $setupFile
    Write-Output 'A01_SETUP done installer'
    $setupArgs = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', $setupFile,
                   '-Commit', $ref, '-HermesHome', $profilePath, '-InstallDir', $source, '-NonInteractive')
    # Use Hermes' locked dependencies and CLI. A01 provides the desktop interface.
    foreach ($stage in @('prerequisites', 'repository', 'venv', 'python-deps', 'config')) {
        Write-Output "A01_SETUP start $stage"
        & "$PSHOME/powershell.exe" @setupArgs -Stage $stage
        if ($LASTEXITCODE -ne 0) { throw "Hermes setup stage failed: $stage" }
        Write-Output "A01_SETUP done $stage"
    }
    Write-Output 'A01_SETUP start publish'
    $python = (& uv python find --no-project 3.14).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $python) { throw 'Hermes bootstrap Python was not found.' }
    & $python -I -X utf8 (Join-Path $source 'hermes_cli/_launchers.py') $bin
    if ($LASTEXITCODE -ne 0) { throw 'Hermes CLI launcher could not be published.' }
    Write-Output 'A01_SETUP done publish'
    Write-Output 'A01_SETUP start complete'
    & "$PSHOME/powershell.exe" @setupArgs -Stage complete
    if ($LASTEXITCODE -ne 0) { throw 'Hermes setup could not be completed.' }
    if (-not (Test-Path -LiteralPath $command)) { throw 'Hermes installation did not complete.' }
    Write-Output 'A01_SETUP done complete'
} finally {
    if (Test-Path -LiteralPath $setupFile) { Remove-Item -LiteralPath $setupFile }
}
