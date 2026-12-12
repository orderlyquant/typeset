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


def _quarto_ok(path: str) -> bool:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    m = re.match(r"\s*(\d+)\.(\d+)", out)
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (1, 8)


def _find_pandoc(quarto: Optional[str]) -> Optional[List[str]]:
    exe = shutil.which("pandoc")
    if exe:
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
    if quarto and not _quarto_ok(quarto):
        quarto = None
    try:
        import typst  # noqa: F401

        typst_py = True
    except ImportError:
        typst_py = False
    return Engines(quarto, _find_pandoc(quarto), shutil.which("typst"), typst_py)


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
    if force == "pandoc" and not engines.pandoc:
        raise EngineError("Pandoc not found. Run: python -m pip install --user typst pypandoc_binary")
    if force in ("quarto", "pandoc"):
        return force
    if quarto_usable:
        return "quarto"
    if pandoc_usable:
        return "pandoc"
    raise EngineError("No engine found. Run: python -m pip install --user typst pypandoc_binary")
