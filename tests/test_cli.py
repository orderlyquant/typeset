from pathlib import Path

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
