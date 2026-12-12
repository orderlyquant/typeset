import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


def _skill():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    _, fm, body = text.split("---", 2)
    return yaml.safe_load(fm), body


def test_frontmatter():
    meta, _ = _skill()
    assert meta["name"] == "typeset"
    assert len(meta["description"]) <= 1024
    assert "PDF" in meta["description"]


def test_referenced_scripts_exist():
    _, body = _skill()
    refs = set(re.findall(r"scripts/([\w./-]+\.py)", body))
    assert {"render.py", "new.py", "templates.py", "doctor.py"} <= refs
    for ref in refs:
        assert (ROOT / "scripts" / ref).is_file(), ref


def test_readme_states_limitations():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in ("TYPESET_HOME", "GITHUB_TOKEN", "build-zip.py", "git pull"):
        assert needle in readme


def test_cloud_snippet_installs_engine_packages():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    cloud = readme.split("## Cloud")[1].split("\n## ")[0]
    assert "typst" in cloud and "pypandoc_binary" in cloud and "requirements.txt" in cloud


def test_install_prerequisites_documented():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in ("gh auth login", "Git Credential Manager", "ExecutionPolicy Bypass"):
        assert needle in readme


def test_dev_requirements_include_runtime():
    assert "-r requirements.txt" in (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")


def test_gitignore_blocks_all_font_formats():
    import subprocess
    for name in ("a.ttc", "a.otc", "a.woff", "a.woff2", "a.otf", "a.ttf", "fonts/x/a.ttc"):
        r = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT)
        assert r.returncode == 0, name


@pytest.mark.parametrize("doc", ["SKILL.md", "README.md"])
def test_writing_conventions_documented(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    for needle in ("{.landscape}", "— Source", "page break", "template-options", "[[Note|alias]]",
                   "--engine pandoc", "fonts:"):
        assert needle in text, (doc, needle)


def test_ci_workflow_shape():
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    on = ci.get(True) or ci.get("on")
    assert on["push"]["branches"] == ["main"] and "pull_request" in on
    job = ci["jobs"]["test"]
    assert "PYTHONUTF8" not in (job.get("env") or {})
    assert {"os": "ubuntu-latest", "python-version": "3.9"} in job["strategy"]["matrix"]["include"]
