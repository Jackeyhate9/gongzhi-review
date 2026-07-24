param(
    [string]$RepositoryUrl = "https://github.com/earthtojake/text-to-cad.git",
    [string]$Ref = "main",
    [string]$ToolDirectory = ".tools/text-to-cad",
    [string]$VenvDirectory = ".venv-cad",
    [switch]$Update
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$toolPath = [System.IO.Path]::GetFullPath((Join-Path $projectRoot $ToolDirectory))
$venvPath = [System.IO.Path]::GetFullPath((Join-Path $projectRoot $VenvDirectory))

if (-not $toolPath.StartsWith($projectRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "ToolDirectory must remain inside the project root."
}
if (-not $venvPath.StartsWith($projectRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "VenvDirectory must remain inside the project root."
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is required. Install it from https://docs.astral.sh/uv/ and retry."
}

$env:GIT_LFS_SKIP_SMUDGE = "1"
if (-not (Test-Path (Join-Path $toolPath ".git"))) {
    git clone --depth 1 --branch $Ref $RepositoryUrl $toolPath
} elseif ($Update) {
    git -C $toolPath fetch --depth 1 origin $Ref
    git -C $toolPath checkout $Ref
    git -C $toolPath pull --ff-only origin $Ref
}

$cadPython = Join-Path $venvPath "Scripts/python.exe"
if (-not (Test-Path $cadPython)) {
    $unixCadPython = Join-Path $venvPath "bin/python"
    if (Test-Path $unixCadPython) {
        $cadPython = $unixCadPython
    } else {
        uv venv $venvPath --python 3.12
        $cadPython = Join-Path $venvPath "Scripts/python.exe"
        if (-not (Test-Path $cadPython)) {
            $cadPython = Join-Path $venvPath "bin/python"
        }
    }
}
$cadSkill = Join-Path $toolPath "skills/cad"
Push-Location $cadSkill
try {
    uv pip install --python $cadPython -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Failed to install text-to-cad requirements." }
    if ($IsWindows -or $env:OS -eq "Windows_NT") {
        # 7.9.3.1.1 currently fails to load its split OCP DLL package on this Windows stack.
        uv pip install --python $cadPython "cadquery-ocp==7.9.3.1"
        if ($LASTEXITCODE -ne 0) { throw "Failed to install the Windows-compatible cadquery-ocp build." }
    }
    $env:PYTHONPATH = Join-Path $projectRoot "src/gongzhi_review/cad/runtime"
    & $cadPython -c "import build123d, cadpy; print('CAD Python imports passed')"
    if ($LASTEXITCODE -ne 0) { throw "CAD runtime import validation failed." }
    & $cadPython scripts/step --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "text-to-cad step CLI validation failed." }
    & $cadPython scripts/inspect --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "text-to-cad inspect CLI validation failed." }
} finally {
    Pop-Location
}

Write-Output "text-to-cad is ready."
Write-Output "CAD_SKILL_DIR=$cadSkill"
Write-Output "CAD_PYTHON_EXECUTABLE=$cadPython"
