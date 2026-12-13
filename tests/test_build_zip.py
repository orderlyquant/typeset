import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_zip_layout(tmp_path):
    out = tmp_path / "typeset.zip"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build-zip.py"), "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8")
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


def _load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_zip", ROOT / "scripts" / "build-zip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_root(tmp_path):
    import shutil
    root = tmp_path / "repo"
    (root / "fonts" / "source-serif-4").mkdir(parents=True)
    (root / "fonts" / "source-serif-4" / "OFL.txt").write_text("ofl")
    (root / "fonts" / "source-serif-4" / "A.otf").write_text("font")
    (root / "fonts" / "licensed").mkdir()
    (root / "fonts" / "licensed" / "Concourse.otf").write_text("secret")
    (root / "fonts" / "Loose.ttf").write_text("secret")
    (root / "SKILL.md").write_text("x")
    for d in ("config", "templates", "wrappers", "starters", "scripts"):
        (root / d).mkdir()
        (root / d / "f.txt").write_text("x")
    return root


def test_zip_excludes_fonts_without_license(tmp_path, capsys):
    mod = _load()
    root = _fake_root(tmp_path)
    out = mod.build_zip(tmp_path / "o.zip", root=root)
    names = zipfile.ZipFile(out).namelist()
    assert "typeset/fonts/source-serif-4/A.otf" in names
    assert "typeset/fonts/source-serif-4/OFL.txt" in names
    assert not any("licensed" in n or "Loose" in n for n in names)
    err = capsys.readouterr().err
    assert "licensed" in err and "Loose.ttf" in err


def test_zip_cli_prints_skipped_font_note(tmp_path):
    root = _fake_root(tmp_path)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build-zip.py"), "--out", str(tmp_path / "o.zip"),
                        "--root", str(root)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert "skipping fonts/licensed" in r.stderr
