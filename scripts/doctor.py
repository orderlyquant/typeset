"""Report available engines and, per role, which font from the chain is installed."""
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from typeset.console import configure_streams  # noqa: E402
from typeset.config import REPO_ROOT, load_fonts_config  # noqa: E402
from typeset.engines import find_engines  # noqa: E402


def _version(cmd: List[str]) -> str:
    try:
        out = subprocess.run(cmd + ["--version"], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return "?"
    return out.strip().splitlines()[0] if out.strip() else "?"


def _available_fonts(engines) -> Optional[set]:
    """Font family names Typst can see (system plus bundled fonts/), or None if no typst CLI."""
    if engines.typst_cli:
        cmd = [engines.typst_cli, "fonts"]
    elif engines.quarto:
        cmd = [engines.quarto, "typst", "fonts"]
    else:
        return None
    try:
        out = subprocess.run(cmd + ["--font-path", str(REPO_ROOT / "fonts")],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    # `quarto typst fonts` writes the list to stderr; the standalone typst CLI uses stdout
    text = (out.stdout or "") + "\n" + (out.stderr or "")
    return {line.strip() for line in text.splitlines() if line.strip()}


# Quarto asks R for SVG charts; R draws SVG through cairo, which on macOS needs XQuartz.
_R_SVG_PROBE = (
    'r <- tryCatch({f <- tempfile(fileext = ".svg"); grDevices::svg(f); grDevices::dev.off(); "SVG_OK"}, '
    'error = function(e) paste("SVG_FAIL", conditionMessage(e)), '
    'warning = function(w) paste("SVG_FAIL", conditionMessage(w))); cat(r)'
)


def r_svg_problem(which=shutil.which, run=subprocess.run, platform=sys.platform) -> Optional[str]:
    """Return a warning if R is installed but cannot draw SVG charts, else None."""
    rscript = which("Rscript")
    if not rscript:
        return None
    try:
        out = run([rscript, "--vanilla", "-e", _R_SVG_PROBE], capture_output=True, text=True,
                  encoding="utf-8", errors="replace", timeout=60).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return None
    if "SVG_OK" in out:
        return None
    if platform == "darwin":
        return ("R can't draw SVG charts: XQuartz is missing. "
                "Install it with `brew install --cask xquartz` (or from xquartz.org), then log out and back in.")
    return ("R can't draw SVG charts (no cairo support). "
            "Install cairo for R, or set `fig-format: png` in the document's front matter.")


def main() -> int:
    configure_streams()
    e = find_engines()
    print("Engines")
    if e.quarto:
        quarto = f"{e.quarto} ({_version([e.quarto])})"
    elif e.quarto_old:
        quarto = f"(found {e.quarto_old}, needs 1.8+)"
    else:
        quarto = "(not found)"
    print(f"  quarto:     {quarto}")
    print(f"  pandoc:     {' '.join(e.pandoc) + ' (' + _version(e.pandoc) + ')' if e.pandoc else '(not found)'}")
    if e.typst_cli:
        typst_cli = f"{e.typst_cli} ({_version([e.typst_cli])})"
    elif e.quarto:
        typst_cli = "(not found; not needed, Quarto brings its own Typst)"
    else:
        typst_cli = "(not found)"
    print(f"  typst CLI:  {typst_cli}")
    print(f"  typst (py): {'available' if e.typst_py else '(not found)'}")
    print("Fonts (first available in each role's chain)")
    available = _available_fonts(e)
    for role, chain in load_fonts_config().items():
        if available is None:
            found = "(unknown — no typst CLI)"
        else:
            found = next((f for f in chain if f in available), "(not found)")
        print(f"  {role + ':':9} {found}")
    if shutil.which("Rscript"):
        problem = r_svg_problem()
        print("R charts (.qmd)")
        print(f"  svg:      {'ok' if problem is None else 'WARNING: ' + problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
