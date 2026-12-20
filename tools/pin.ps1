$ErrorActionPreference = 'Stop'
$work = Join-Path $PSScriptRoot '../.work'
$pin = Join-Path $work 'pin'
$exe = Join-Path $pin 'bin/agni.exe'
$zip = Join-Path $work 'agni-0.9.0-windows-x64.zip'
$archiveHash = '81189ef8e2364b15f08eba804be849e7af46ffc6f69b9a37dd9d13bcce0ad275'
$compilerHash = '507008178c85890405792ffbbd33fbfe53887d56d6b09e9d92b02e0fc8c29e63'
if (!(Test-Path -LiteralPath $exe)) {
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    if (!(Test-Path -LiteralPath $zip)) {
        $url = 'https://github.com/willramanand/agni/releases/download/v0.9.0/agni-0.9.0-windows-x64.zip'
        Invoke-WebRequest -Uri $url -OutFile $zip
    }
    if ((Get-FileHash -LiteralPath $zip).Hash -ne $archiveHash) { throw 'Unexpected Agni release archive' }
    Expand-Archive -LiteralPath $zip -DestinationPath $pin
}
if ((Get-FileHash -LiteralPath $exe).Hash -ne $compilerHash) { throw 'Unexpected compiler binary' }
& $exe --version
if ($LASTEXITCODE) { throw 'Compiler failed to start' }
