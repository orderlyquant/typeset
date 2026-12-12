import re
from pathlib import Path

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
