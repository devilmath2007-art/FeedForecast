param([ValidateSet('Start','Stop')][string]$Action)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$project = Split-Path -Parent $PSScriptRoot
$helper = Join-Path $PSScriptRoot 'launcher.py'
$candidates = New-Object 'System.Collections.Generic.List[string]'
function Add-Python([string]$path) {
    if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) {
        $full = [IO.Path]::GetFullPath($path)
        if (-not $candidates.Contains($full)) { $candidates.Add($full) }
    }
}
try {
    if ($Action -eq 'Stop') {
        $stateFile = Join-Path $project '.feedforecast_runtime\state.json'
        if (Test-Path -LiteralPath $stateFile) {
            $state = Get-Content -LiteralPath $stateFile -Raw -Encoding UTF8 | ConvertFrom-Json
            Add-Python $state.python_executable
        }
    }
    if ($env:FEEDFORECAST_PYTHON) {
        Add-Python $env:FEEDFORECAST_PYTHON
        if ($candidates.Count -eq 0) { throw 'FEEDFORECAST_PYTHON does not point to an existing Python executable.' }
    } else {
        Add-Python (Join-Path $project '.venv\Scripts\python.exe')
        Add-Python (Join-Path $project 'venv\Scripts\python.exe')
        # Conda's user-owned environment registry is portable across usernames.
        $registered = Join-Path $env:USERPROFILE '.conda\environments.txt'
        if (Test-Path -LiteralPath $registered) {
            $envs = @(Get-Content -LiteralPath $registered -Encoding UTF8 | Where-Object { $_.Trim() })
            foreach ($path in $envs) { if ((Split-Path -Leaf $path.Trim()) -eq 'condamin') { Add-Python (Join-Path $path.Trim() 'python.exe') } }
        }
        if ($env:CONDA_PREFIX) { Add-Python (Join-Path $env:CONDA_PREFIX 'python.exe') }
        foreach ($cmd in @(Get-Command conda.exe,conda.bat -ErrorAction SilentlyContinue)) {
            try {
                $envList = (& $cmd.Source env list --json 2>$null | Out-String | ConvertFrom-Json).envs
                foreach ($path in $envList) { if ((Split-Path -Leaf $path) -eq 'condamin') { Add-Python (Join-Path $path 'python.exe') } }
            } catch { }
        }
        foreach ($cmd in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
            if ($cmd.Source -notlike '*\WindowsApps\*') { Add-Python $cmd.Source }
        }
        if (Get-Command py.exe -ErrorAction SilentlyContinue) {
            try { $pyPath = (& py.exe -3.12 -c 'import sys;print(sys.executable)' 2>$null | Out-String).Trim(); Add-Python $pyPath } catch { }
        }
    }
    if ($candidates.Count -eq 0) { throw 'Python was not found. Prepare Python 3.12 64-bit / condamin. See README_KR.md. Nothing was installed.' }
    foreach ($python in $candidates) {
        if ($Action -eq 'Start') {
            Write-Host ('Checking Python: ' + $python)
            try {
                $diagnostic = (& $python -B -X utf8 $helper probe 2>&1 | Out-String).Trim()
                $probeCode = $LASTEXITCODE
                $probe = $diagnostic | ConvertFrom-Json
                if ($probeCode -ne 0 -or -not $probe.ok) {
                    Write-Host ('Environment unavailable: ' + ($probe.errors -join '; '))
                    continue
                }
            } catch { Write-Host ('Python probe failed: ' + $_.Exception.Message); continue }
        }
        & $python -B -X utf8 $helper $Action.ToLowerInvariant()
        exit $LASTEXITCODE
    }
    throw 'No compatible Python environment. Required libraries/versions are listed above and in README_KR.md. No installation or environment change was performed.'
} catch {
    Write-Host ('ERROR: ' + $_.Exception.Message)
    exit 1
}
