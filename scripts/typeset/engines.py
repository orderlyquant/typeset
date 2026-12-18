"""Discover rendering engines (Quarto, Pandoc, Typst) and pick one."""
import os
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


def _known_quarto_locations() -> List[Path]:
    """Where editors and installers put a Quarto that is not on PATH (Positron, RStudio, Quarto itself)."""
    home = Path.home()
    out: List[Path] = []
    for var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if not base:
            continue
        b = Path(base)
        sub = Path("Programs") if var == "LOCALAPPDATA" else Path()
        out += [
            b / sub / "Positron" / "resources" / "app" / "quarto" / "bin" / "quarto.exe",
            b / sub / "Quarto" / "bin" / "quarto.exe",
            b / "RStudio" / "resources" / "app" / "bin" / "quarto" / "bin" / "quarto.exe",
            b / "RStudio" / "bin" / "quarto" / "bin" / "quarto.exe",
        ]
    for app_dir in (Path("/Applications"), home / "Applications"):
        out += [
            app_dir / "Positron.app" / "Contents" / "Resources" / "app" / "quarto" / "bin" / "quarto",
            app_dir / "RStudio.app" / "Contents" / "Resources" / "app" / "quarto" / "bin" / "quarto",
            app_dir / "quarto" / "bin" / "quarto",
        ]
    out += [
        Path("/usr/share/positron/resources/app/quarto/bin/quarto"),
        Path("/usr/lib/rstudio/resources/app/bin/quarto/bin/quarto"),
        Path("/opt/quarto/bin/quarto"),
        home / ".local" / "bin" / "quarto",
    ]
    return out


def _quarto_candidates() -> List[str]:
    """Quarto executables to try, best first: QUARTO_PATH, PATH, then known install locations."""
    found: List[str] = []
    env = os.environ.get("QUARTO_PATH")
    if env:
        found.append(env)
    on_path = shutil.which("quarto")
    if on_path:
        found.append(on_path)
    for loc in _known_quarto_locations():
        if loc.is_file():
            found.append(str(loc))
    seen, unique = set(), []
    for c in found:
        key = os.path.normcase(os.path.abspath(c))
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def find_engines() -> Engines:
    quarto, quarto_old = None, None
    for candidate in _quarto_candidates():
        v = _quarto_version(candidate)
        if v and tuple(int(x) for x in v.split(".")[:2]) >= MIN_QUARTO:
            quarto = candidate
            break
        if quarto_old is None:
            quarto_old = v
    if quarto:
        quarto_old = None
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
            raise EngineError("Rendering .qmd needs Quarto 1.8+: https://quarto.org/docs/get-started/ (or set QUARTO_PATH to its quarto executable)")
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
