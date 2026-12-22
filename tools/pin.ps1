$ErrorActionPreference = 'Stop'
$work = Join-Path $PSScriptRoot '../.work'
$pin = Join-Path $work 'pin'
$exe = Join-Path $pin 'bin/agni.exe'
$zip = Join-Path $work 'agni-0.10.0-windows-x64.zip'
$archiveHash = '4013aae3d318b4a7c131d7af7ed7fcd04bd4d6ddee68be171a5006b37d6cde76'
$compilerHash = '6a15b98a1d047e9e4502a282eff0e05ee117bf9f940697d1a38db160e7a3a8ed'
if (!(Test-Path -LiteralPath $exe)) {
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    if (!(Test-Path -LiteralPath $zip)) {
        $url = 'https://github.com/willramanand/agni/releases/download/v0.10.0/agni-0.10.0-windows-x64.zip'
        Invoke-WebRequest -Uri $url -OutFile $zip
    }
    if ((Get-FileHash -LiteralPath $zip).Hash -ne $archiveHash) { throw 'Unexpected Agni release archive' }
    Expand-Archive -LiteralPath $zip -DestinationPath $pin
}
if ((Get-FileHash -LiteralPath $exe).Hash -ne $compilerHash) { throw 'Unexpected compiler binary' }
& $exe --version
if ($LASTEXITCODE) { throw 'Compiler failed to start' }
