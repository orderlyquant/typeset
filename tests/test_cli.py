from pathlib import Path

import pytest  # noqa: F401

from conftest import run_cli


def test_templates_cli_lists_all():
    out = run_cli("templates.py")
    assert all(n in out for n in ("concourse", "equity", "report"))


def test_doctor_reports_roles():
    out = run_cli("doctor.py")
    assert all(r in out for r in ("body", "table", "code", "math"))


def test_new_cli_prints_path(tmp_path):
    out = run_cli("new.py", "CLI doc", "--dir", str(tmp_path)).strip()
    assert out.endswith("_cli-doc.md") and (tmp_path / Path(out.strip()).name).is_file()


def test_cli_survives_legacy_console_codepage(engine, tmp_path):
    import os
    import subprocess
    import sys
    from typeset.config import REPO_ROOT
    src = tmp_path / "\u7b14\u8bb0.md"   # characters cp1252 cannot encode
    src.write_text("# x\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    r = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "render.py"), str(src), "--engine", engine],
                       env=env, capture_output=True)
    assert r.returncode == 0, r.stderr
    assert "\u7b14\u8bb0.pdf".encode("utf-8") in r.stdout


class _Proc:
    def __init__(self, stdout):
        self.stdout = stdout
        self.returncode = 0


def _probe(stdout, platform):
    import doctor
    return doctor.r_svg_problem(which=lambda name: "/usr/bin/Rscript",
                                run=lambda *a, **k: _Proc(stdout), platform=platform)


def test_r_svg_ok_is_silent():
    assert _probe("SVG_OK", "darwin") is None


def test_r_svg_failure_on_mac_points_to_xquartz():
    msg = _probe("SVG_FAIL failed to load cairo DLL", "darwin")
    assert msg and "XQuartz" in msg and "brew install --cask xquartz" in msg


def test_r_svg_failure_elsewhere_has_no_mac_hint():
    msg = _probe("SVG_FAIL", "linux")
    assert msg and "xquartz" not in msg.lower() and "fig-format: png" in msg


def test_r_svg_skipped_without_r():
    import doctor
    assert doctor.r_svg_problem(which=lambda name: None) is None


def test_doctor_reports_r_charts_when_r_present():
    import shutil
    out = run_cli("doctor.py")
    if shutil.which("Rscript"):
        assert "R charts" in out


def test_available_fonts_reads_quartos_stderr(monkeypatch):
    """`quarto typst fonts` prints the family list on stderr, not stdout."""
    import doctor
    from typeset.engines import Engines

    class Out:
        returncode = 0
        stdout = ""
        stderr = "Source Serif 4\nDejaVu Sans Mono\n"

    monkeypatch.setattr(doctor.subprocess, "run", lambda *a, **k: Out())
    e = Engines("/fake/quarto", None, None, False)
    assert doctor._available_fonts(e) == {"Source Serif 4", "DejaVu Sans Mono"}
