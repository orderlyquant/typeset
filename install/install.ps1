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

$Py = $null
foreach ($c in @('python', 'python3', 'py')) {
    if (Get-Command $c -ErrorAction SilentlyContinue) { $Py = $c; break }
}
if (-not $Py) { Write-Error 'Python 3 not found. Install it first.'; exit 1 }

# 1. Clone or update
if (Test-Path (Join-Path $HomeDir '.git')) {
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    git -C $HomeDir rev-parse --abbrev-ref '@{u}' 2>$null | Out-Null
    $ErrorActionPreference = $prev
    if ($LASTEXITCODE -eq 0) {
        git -C $HomeDir pull --ff-only
        if ($LASTEXITCODE -ne 0) { Write-Warning 'git pull failed; continuing with the existing checkout' }
    } else {
        Write-Warning "no upstream configured for $HomeDir; skipping git pull"
    }
} elseif (Test-Path $HomeDir) {
    Write-Warning "$HomeDir exists but is not a git clone; using it as is"
} else {
    git clone $RepoUrl $HomeDir
    if ($LASTEXITCODE -ne 0) { Write-Error 'git clone failed'; exit 1 }
}

# 2. Python dependencies (no --user inside a virtualenv)
$UserFlag = @('--user')
& $Py -c 'import sys; sys.exit(0 if sys.prefix != sys.base_prefix else 1)'
if ($LASTEXITCODE -eq 0) { $UserFlag = @() }
if ($env:TYPESET_SKIP_PIP -eq '1') {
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
    }
    Write-Host "Linked $target -> $HomeDir"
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
