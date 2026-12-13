import base64
import functools
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from typeset.engines import find_engines  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "samples"

# An 8x8 black RGB PNG used by samples that embed an image.
DOT_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAADElEQVR42mNgGB4AAADIAAGTvaWOAAAAAElFTkSuQmCC"
)

if not (SAMPLES / "dot.png").exists():
    SAMPLES.mkdir(exist_ok=True)
    (SAMPLES / "dot.png").write_bytes(DOT_PNG)


def copy_sample(name: str, directory: Path) -> Path:
    """Copy samples/<name> (plus dot.png if it uses it) into directory (created if needed); return the copy."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / name
    shutil.copyfile(SAMPLES / name, dest)
    if "dot.png" in dest.read_text(encoding="utf-8"):
        shutil.copyfile(SAMPLES / "dot.png", directory / "dot.png")
    return dest


def pdf_text(pdf: Path) -> str:
    """Text of a PDF via pdftotext if present, else pypdf; skip the test if neither is available.

    NFKC-folded: typst 0.13 (Quarto's) and 0.14 map the same superscript glyph to "¹" and "1",
    and captions join "Figure" and its number with a no-break space.
    """
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, text=True,
                             encoding="utf-8", check=True)
        text = out.stdout
    else:
        try:
            from pypdf import PdfReader
        except ImportError:
            pytest.skip("neither pdftotext nor pypdf is available")
        text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf)).pages)
    return unicodedata.normalize("NFKC", text)


def normalize_ws(s: str) -> str:
    """Collapse all runs of whitespace to single spaces."""
    return re.sub(r"\s+", " ", s).strip()


_ENGINES = None


def _engines():
    global _ENGINES
    if _ENGINES is None:
        _ENGINES = find_engines()
    return _ENGINES


@pytest.fixture(params=["quarto", "pandoc"])
def engine(request):
    e = _engines()
    if request.param == "quarto" and not e.quarto:
        pytest.skip("Quarto 1.8+ not available")
    if request.param == "pandoc" and not (e.pandoc and (e.typst_cli or e.typst_py)):
        pytest.skip("Pandoc + typst not available")
    return request.param


def _quarto_rscript():
    """The Rscript Quarto's knitr engine runs: QUARTO_R (an R bin folder or Rscript itself), else PATH."""
    explicit = os.environ.get("QUARTO_R")
    if explicit:
        p = Path(explicit)
        if p.is_dir():
            p = p / ("Rscript.exe" if sys.platform == "win32" else "Rscript")
        return str(p) if p.is_file() else None
    return shutil.which("Rscript")


@functools.lru_cache(maxsize=None)
def _has_r_packages() -> bool:
    rscript = _quarto_rscript()
    if not rscript:
        return False
    try:
        # Quarto's knitr engine needs rmarkdown as well as knitr; report.qmd also uses ggplot2.
        proc = subprocess.run([rscript, "-e", "library(knitr); library(rmarkdown); library(ggplot2)"],
                              capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


_E = _engines()
needs_both_engines = pytest.mark.skipif(
    not (_E.quarto and _E.pandoc and (_E.typst_cli or _E.typst_py)),
    reason="needs both Quarto and Pandoc + typst",
)
needs_quarto_and_r = pytest.mark.skipif(
    not _E.quarto or not _has_r_packages(),  # R is probed only when Quarto exists
    reason="needs Quarto plus R with knitr, rmarkdown and ggplot2",
)


def run_cli(script: str, *args: str) -> str:
    """Run scripts/<script> with the current interpreter, assert exit 0, return stdout."""
    path = Path(__file__).resolve().parent.parent / "scripts" / script
    proc = subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"{script} exited {proc.returncode}: {proc.stderr}"
    return proc.stdout
