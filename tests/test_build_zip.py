import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_zip_layout(tmp_path):
    out = tmp_path / "typeset.zip"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build-zip.py"), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert out.exists()
    names = zipfile.ZipFile(out).namelist()
    assert "typeset/SKILL.md" in names
    assert "typeset/fonts/source-serif-4/OFL.txt" in names
    assert any(n.startswith("typeset/templates/") for n in names)
    assert any(n.startswith("typeset/scripts/") for n in names)
    assert all(n.startswith("typeset/") and "\\" not in n for n in names)
    assert not any(n.startswith("typeset/tests/") for n in names)
    assert not any("__pycache__" in n for n in names)
    for excluded in ("install", ".git", ".github", "dist"):
        assert not any(n.startswith(f"typeset/{excluded}/") for n in names)
