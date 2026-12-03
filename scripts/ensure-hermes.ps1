$ErrorActionPreference = 'Stop'
$systemModules = Join-Path $PSHOME 'Modules'
$env:PSModulePath = $systemModules + [IO.Path]::PathSeparator + $env:PSModulePath
Import-Module (Join-Path $systemModules 'Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1')
$profilePath = $env:HERMES_HOME
if (-not $profilePath) { throw 'Hermes instance path is missing.' }
$command = Join-Path $profilePath 'bin\hermes.exe'
$ref = 'bf0203a794a07aac3ff764972ab9087baa4e4f4e'
$setupFile = Join-Path ([IO.Path]::GetTempPath()) ('yordamchi-ai-' + [guid]::NewGuid() + '.ps1')
try {
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/NousResearch/hermes-agent/$ref/scripts/install.ps1" -OutFile $setupFile
    & $setupFile -Commit $ref -HermesHome $profilePath -InstallDir (Join-Path $profilePath 'hermes-agent') -NonInteractive
    if (-not (Test-Path -LiteralPath $command)) { throw 'Hermes installation did not complete.' }
} finally {
    if (Test-Path -LiteralPath $setupFile) { Remove-Item -LiteralPath $setupFile }
}
