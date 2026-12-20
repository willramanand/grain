param([switch] $Strict)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot/../..").Path
Set-Location -LiteralPath $root
$source = "$root/.work/ref-src"
$profile = if ($Strict) { "strict" } else { "fast" }
$build = "$root/.work/ref-$profile"
$contract = Get-Content -Raw bench/Grain-Benchmark-Kit/contract.json | ConvertFrom-Json
$pin = $contract.baseline
$simd = "16450dae9528727e500e7254f635a671f9c7ee2d"

function Assert-Revision([string] $Path, [string] $Commit) {
    if ((git -C $Path rev-parse HEAD) -ne $Commit -or (git -C $Path status --porcelain)) {
        throw "Unverified source in $Path. Start from a clean checkout of $Commit."
    }
}

if (-not (Test-Path -LiteralPath $source)) {
    git clone --depth 1 --branch $pin.release $pin.repository $source
    if ($LASTEXITCODE -ne 0) { throw "clone failed" }
}
Assert-Revision $source $pin.commit
if ((git -C $source rev-list -n 1 $pin.release) -ne $pin.commit) { throw "Unexpected release tag" }
$fp = if ($Strict) { "ON" } else { "OFF" }
cmake -S bench/reference -B $build -T ClangCL -A x64 "-DFN2_SOURCE=$source" "-DFASTNOISE2_STRICT_FP=$fp" "-DCPM_SOURCE_CACHE="
if ($LASTEXITCODE -ne 0) { throw "configure failed" }
Assert-Revision "$build/_deps/fastsimd-src" $simd
$cache = Get-Content "$build/CMakeCache.txt"
foreach ($option in @("FASTNOISE2_STRICT_FP:BOOL=$fp", "FASTNOISE2_TOOLS:BOOL=OFF", "FASTNOISE2_TESTS:BOOL=OFF", "BUILD_SHARED_LIBS:BOOL=OFF")) {
    if ($option -notin $cache) { throw "missing cache option $option" }
}
cmake --build $build --config Release --parallel 4 --target reference rank_edge ref_diagnostics
if ($LASTEXITCODE -ne 0) { throw "build failed" }
