"""Discover rendering engines (Quarto, Pandoc, Typst) and pick one."""
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


class EngineError(RuntimeError):
    """No usable engine for the requested render."""


@dataclass
class Engines:
    quarto: Optional[str]
    pandoc: Optional[List[str]]
    typst_cli: Optional[str]
    typst_py: bool
    quarto_old: Optional[str] = None  # version string of a Quarto that was found but is older than 1.8


MIN_QUARTO = (1, 8)
MIN_PANDOC = (3, 1)  # first Pandoc with a Typst writer


def _version_of(argv: List[str]) -> str:
    try:
        return subprocess.run(argv + ["--version"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _quarto_version(path: str) -> Optional[str]:
    m = re.match(r"\s*(\d+(?:\.\d+)*)", _version_of([path]))
    return m.group(1) if m else None


def _pandoc_version(exe: str) -> Optional[tuple]:
    m = re.search(r"pandoc(?:\.exe)?\s+(\d+)\.(\d+)", _version_of([exe]))
    return (int(m.group(1)), int(m.group(2))) if m else None


def _find_pandoc(quarto: Optional[str]) -> Optional[List[str]]:
    exe = shutil.which("pandoc")
    if exe:
        v = _pandoc_version(exe)
        if v is not None and v >= MIN_PANDOC:  # older Pandoc has no Typst writer
            return [exe]
    if quarto:
        return [quarto, "pandoc"]
    try:
        import pypandoc

        return [pypandoc.get_pandoc_path()]
    except Exception:
        return None


def find_engines() -> Engines:
    quarto = shutil.which("quarto")
    quarto_old = None
    if quarto:
        v = _quarto_version(quarto)
        if not v or tuple(int(x) for x in v.split(".")[:2]) < MIN_QUARTO:
            quarto, quarto_old = None, v
    try:
        import typst  # noqa: F401

        typst_py = True
    except ImportError:
        typst_py = False
    return Engines(quarto, _find_pandoc(quarto), shutil.which("typst"), typst_py, quarto_old)


def choose_engine(src: Path, engines: Engines, force: Optional[str] = None) -> str:
    """Return "quarto" or "pandoc" for src."""
    has_typst = bool(engines.typst_cli or engines.typst_py)
    quarto_usable = bool(engines.quarto)
    pandoc_usable = bool(engines.pandoc) and has_typst
    if Path(src).suffix.lower() == ".qmd":
        if not quarto_usable:
            raise EngineError("Rendering .qmd needs Quarto 1.8+: https://quarto.org/docs/get-started/")
        return "quarto"
    if force == "quarto" and not quarto_usable:
        raise EngineError("Quarto 1.8+ not found: https://quarto.org/docs/get-started/")
    if force == "pandoc" and not pandoc_usable:
        raise EngineError(
            "Pandoc and a Typst backend are both needed. Run: python -m pip install --user typst pypandoc_binary")
    if force in ("quarto", "pandoc"):
        return force
    if quarto_usable:
        return "quarto"
    if pandoc_usable:
        return "pandoc"
    raise EngineError("No engine found. Run: python -m pip install --user typst pypandoc_binary")
