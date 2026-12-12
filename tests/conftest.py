import base64
import shutil
import sys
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
    """Copy samples/<name> plus dot.png into directory (created if needed); return the copy."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SAMPLES / "dot.png", directory / "dot.png")
    dest = directory / name
    shutil.copyfile(SAMPLES / name, dest)
    return dest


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
