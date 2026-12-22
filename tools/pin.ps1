$ErrorActionPreference = 'Stop'
$work = Join-Path $PSScriptRoot '../.work'
$pin = Join-Path $work 'pin'
$exe = Join-Path $pin 'bin/agni.exe'
$zip = Join-Path $work 'agni-0.10.1-windows-x64.zip'
$archiveHash = 'b4f0366b4625ecc0eb91834e60a2c6a1a89fa1a1420eaf056a27540e19ee9dbc'
$compilerHash = 'ec9a0a208694d01216542aa61e6db4695c744f293816f1e4bd5da5eb3f83dbf8'
if (!(Test-Path -LiteralPath $exe)) {
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    if (!(Test-Path -LiteralPath $zip)) {
        $url = 'https://github.com/willramanand/agni/releases/download/v0.10.1/agni-0.10.1-windows-x64.zip'
        Invoke-WebRequest -Uri $url -OutFile $zip
    }
    if ((Get-FileHash -LiteralPath $zip).Hash -ne $archiveHash) { throw 'Unexpected Agni release archive' }
    Expand-Archive -LiteralPath $zip -DestinationPath $pin
}
if ((Get-FileHash -LiteralPath $exe).Hash -ne $compilerHash) { throw 'Unexpected compiler binary' }
& $exe --version
if ($LASTEXITCODE) { throw 'Compiler failed to start' }
