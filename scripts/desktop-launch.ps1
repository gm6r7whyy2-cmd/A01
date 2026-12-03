$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8:backslashreplace'
$env:PYTHONUNBUFFERED = '1'
$project = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $project
$logFolder = Join-Path $env:LOCALAPPDATA 'Yordamchi-Desktop'
New-Item -ItemType Directory -Path $logFolder -Force | Out-Null
$logFile = Join-Path $logFolder 'setup.log'
Set-Content -LiteralPath $logFile -Value 'Yordamchi desktop bootstrap' -Encoding UTF8
$webviewId = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
$webviewPaths = @("HKCU:\Software\$webviewId", "HKLM:\Software\$webviewId", "HKLM:\Software\WOW6432Node\$webviewId")
$webviewReady = $webviewPaths | ForEach-Object {
    Get-ItemPropertyValue -LiteralPath $_ -Name pv -ErrorAction SilentlyContinue
} | Where-Object { $_ -and $_ -ne '0.0.0.0' } | Select-Object -First 1
if (-not $webviewReady) {
    $runtimeSetup = Join-Path ([IO.Path]::GetTempPath()) ('yordamchi-webview-' + [guid]::NewGuid() + '.exe')
    try {
        Add-Content -LiteralPath $logFile -Value 'Installing Microsoft Edge WebView2 Runtime.'
        Invoke-WebRequest -UseBasicParsing 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $runtimeSetup
        $signature = Get-AuthenticodeSignature -LiteralPath $runtimeSetup
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=Microsoft Corporation') {
            throw 'WebView2 Microsoft imzosi tasdiqlanmadi.'
        }
        $bootstrap = Start-Process -FilePath $runtimeSetup -ArgumentList '/silent','/install' -WindowStyle Hidden -Wait -PassThru
        if ($bootstrap.ExitCode -ne 0) { throw 'Microsoft Edge WebView2 ornatilmadi.' }
    } finally {
        if (Test-Path -LiteralPath $runtimeSetup) { Remove-Item -LiteralPath $runtimeSetup }
    }
}
$env:PATH = (Join-Path $env:USERPROFILE '.local\bin') + [IO.Path]::PathSeparator + $env:PATH
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    $installer = Join-Path ([IO.Path]::GetTempPath()) ('yordamchi-uv-' + [guid]::NewGuid() + '.ps1')
    try {
        Invoke-WebRequest -UseBasicParsing 'https://astral.sh/uv/0.13.6/install.ps1' -OutFile $installer
        & $installer
    } finally { Remove-Item -LiteralPath $installer -ErrorAction SilentlyContinue }
}
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'Yordamchi-Desktop\runtime'
$uvOptions = @{
    FilePath = (Get-Command uv -CommandType Application).Source
    ArgumentList = @('sync','--python','3.11','--frozen','--no-install-project','--no-dev','--extra','desktop','--extra','calls')
    WindowStyle = 'Hidden'
    Wait = $true
    PassThru = $true
    RedirectStandardError = $logFile
    RedirectStandardOutput = (Join-Path $logFolder 'setup-output.log')
}
$sync = Start-Process @uvOptions
if ($sync.ExitCode -ne 0) { throw 'Desktop kutubxonalarini yuklashda xato.' }
$env:PYTHONPATH = Join-Path $project 'src'
$python = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts\pythonw.exe'
Start-Process -FilePath $python -ArgumentList '-m','hermes_personal_agent.cli','desktop' -WindowStyle Hidden
