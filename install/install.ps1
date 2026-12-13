# Install typeset: clone/update ~\.typeset, install Python deps, link into skill folders, run doctor.
# Env: TYPESET_HOME (clone location), TYPESET_SKILL_DIRS (semicolon-separated link parents; for tests),
#      TYPESET_SKIP_PIP=1 (skip pip). No admin rights needed (junctions, not symlinks).
$ErrorActionPreference = 'Stop'

$RepoUrl = 'https://github.com/orderlyquant/typeset'
$UserHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
$HomeDir = if ($env:TYPESET_HOME) { $env:TYPESET_HOME } else { Join-Path $UserHome '.typeset' }
$SkillDirs = if ($env:TYPESET_SKILL_DIRS) {
    $env:TYPESET_SKILL_DIRS -split [IO.Path]::PathSeparator | Where-Object { $_ }
} else {
    @((Join-Path $UserHome '.claude\skills'), (Join-Path $UserHome '.agents\skills'))
}

# A candidate counts only if it runs and reports Python 3. This skips the Microsoft Store stub
# (WindowsApps\python.exe), which exists on PATH but only opens the Store.
function Test-Python($cmd) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { return $false }
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try {
        $out = & $cmd --version 2>&1 | Out-String
        $ok = ($LASTEXITCODE -eq 0) -and ($out -match 'Python 3\.')
    } catch { $ok = $false }
    $ErrorActionPreference = $prev
    return $ok
}
$Py = $null
$candidates = @('python', 'python3', 'py')
if ($env:PYTHON) { $candidates = @($env:PYTHON) + $candidates }
foreach ($c in $candidates) {
    if (Test-Python $c) { $Py = $c; break }
}

# 1. Clone or update
if (Test-Path (Join-Path $HomeDir '.git')) {
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    git -C $HomeDir rev-parse --abbrev-ref '@{u}' 2>$null | Out-Null
    $ErrorActionPreference = $prev
    if ($LASTEXITCODE -eq 0) {
        # Windows PowerShell 5.1 turns git's stderr progress into a terminating error under 'Stop'.
        $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        git -C $HomeDir pull --ff-only 2>&1 | Out-Host
        $pullExit = $LASTEXITCODE
        $ErrorActionPreference = $prev
        if ($pullExit -ne 0) { Write-Warning 'git pull failed; continuing with the existing checkout' }
    } else {
        Write-Warning "no upstream configured for $HomeDir; skipping git pull"
    }
} elseif (Test-Path $HomeDir) {
    Write-Warning "$HomeDir exists but is not a git clone; using it as is"
} else {
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    git clone $RepoUrl $HomeDir 2>&1 | Out-Host
    $cloneExit = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($cloneExit -ne 0) { Write-Error 'git clone failed'; exit 1 }
}

# 2. Python dependencies (no --user inside a virtualenv)
$UserFlag = @('--user')
if ($Py) {
    & $Py -c 'import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)'
    if ($LASTEXITCODE -eq 0) { $UserFlag = @() }
}
if (-not $Py) {
    Write-Warning 'skipping pip: no working Python'
} elseif ($env:TYPESET_SKIP_PIP -eq '1') {
    Write-Host 'TYPESET_SKIP_PIP=1: skipping pip'
} else {
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & $Py -m pip install @UserFlag -r (Join-Path $HomeDir 'requirements.txt')
    $pipExit = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($pipExit -ne 0) {
        Write-Warning 'pip install failed; continuing. Use a virtualenv, or re-run pip install -r requirements.txt yourself.'
    }
}

# 3. Link into skill folders
$Stamp = Get-Date -Format 'yyyyMMddHHmmss'
foreach ($dir in $SkillDirs) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $target = Join-Path $dir 'typeset'
    $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
    if ($item) {
        if ($item.LinkType) {
            # Existing junction/symlink: remove the link only, never its contents.
            [System.IO.Directory]::Delete($target, $false)
        } elseif ($item.PSIsContainer -and (Test-Path (Join-Path $target '.typeset-copy'))) {
            # A copy made by an earlier run of this installer: replace it instead of backing it up again.
            Remove-Item -Recurse -Force -LiteralPath $target
        } elseif ($item.PSIsContainer) {
            Move-Item -LiteralPath $target -Destination "$target.bak-$Stamp"
            Write-Host "Existing directory moved to $target.bak-$Stamp"
        }
    }
    try {
        New-Item -ItemType Junction -Path $target -Target $HomeDir | Out-Null
    } catch {
        Write-Warning 'linking failed; copying instead'
        Copy-Item -Recurse -Path $HomeDir -Destination $target
        Set-Content -Path (Join-Path $target '.typeset-copy') -Value 'copy made by install.ps1'
        Write-Warning "$target is a copy, not a link: re-run this installer after every git pull."
    }
    Write-Host "Linked $target -> $HomeDir"
}

# No working Python: the links are in place, but the scripts cannot run yet.
if (-not $Py) {
    [Console]::Error.WriteLine("error: no working Python 3 found (python, python3 and py were missing or failed '--version').")
    [Console]::Error.WriteLine('       Install Python 3.9+ for your user only, no admin needed: download the python.org installer,')
    [Console]::Error.WriteLine('       choose "Install for me only" and tick "Add python.exe to PATH". Then re-run this installer.')
    exit 1
}

# 4. Doctor, and offer the pip fallback if no engine is usable
$Doctor = Join-Path $HomeDir 'scripts\doctor.py'
& $Py $Doctor
$Probe = @'
import sys
sys.path.insert(0, sys.argv[1])
from typeset.engines import find_engines
e = find_engines()
print(1 if e.quarto or (e.pandoc and (e.typst_cli or e.typst_py)) else 0)
'@
$prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
$HaveEngine = & $Py -c $Probe (Join-Path $HomeDir 'scripts') 2>$null
$ErrorActionPreference = $prev
if ("$HaveEngine".Trim() -ne '1') {
    $UserText = if ($UserFlag.Count) { '--user ' } else { '' }
    $Cmd = "$Py -m pip install ${UserText}typst pypandoc_binary"
    Write-Host "No rendering engine found. Fallback: $Cmd"
    try { $answer = Read-Host 'Install fallback tools now? [y/N]' } catch { $answer = '' }
    if ($answer -match '^(y|yes)$') {
        & $Py -m pip install @UserFlag typst pypandoc_binary
    } else {
        Write-Host 'Skipped.'
    }
}
