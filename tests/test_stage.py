import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from typeset.config import load_fonts_config
from typeset.stage import read_front_matter, resolve_fonts, stage
from typeset.templates import bundle_template, get_template


def test_stage_cleans_up_on_error(tmp_path):
    src = tmp_path / "d.md"; src.write_text("# x")
    with pytest.raises(RuntimeError):
        with stage(src, get_template("concourse"), load_fonts_config(), {}) as s:
            d = s.dir; raise RuntimeError
    assert not d.exists()


def test_stage_cross_drive_fallback(tmp_path, monkeypatch):
    src = tmp_path / "d.md"; src.write_text("# x")
    monkeypatch.setattr("os.path.relpath", lambda *a, **k: (_ for _ in ()).throw(ValueError("different drive")))
    with stage(src, get_template("concourse"), load_fonts_config(), {}) as s:
        assert s.dir == tmp_path / ".typeset-tmp"
    assert not (tmp_path / ".typeset-tmp").exists()


def test_stage_files_and_relative_paths(tmp_path):
    src = tmp_path / "d.md"; src.write_text("# x")
    t = get_template("concourse")
    with stage(src, t, {"body": ["A", "B"]}, {"k": "v"}) as s:
        assert s.template_partial.read_text(encoding="utf-8") == bundle_template(t)
        assert "typeset-doc.with" in s.show_partial.read_text(encoding="utf-8")
        meta = yaml.safe_load(s.meta_file.read_text(encoding="utf-8"))
        assert meta["typeset-fonts"] == {"body": ["A", "B"]}
        assert meta["typeset-options"] == {"k": "v"}
        rel = s.rel_from_doc(s.template_partial)
        assert not Path(rel).is_absolute()
        assert (src.parent / rel).resolve() == s.template_partial.resolve()
        assert "\\" not in rel
        d = s.dir
    assert not d.exists()


def test_front_matter_obsidian(tmp_path):
    p = tmp_path / "o.md"; p.write_text("---\ntags: [a, b]\ncreated: 2026-12-12\nfonts:\n  body: [EB Garamond]\n---\n# H\n")
    assert read_front_matter(p)["fonts"] == {"body": ["EB Garamond"]}


def test_no_front_matter(tmp_path):
    p = tmp_path / "n.md"; p.write_text("# H\n"); assert read_front_matter(p) == {}


def test_bad_front_matter(tmp_path):
    p = tmp_path / "b.md"; p.write_text("---\na: [unclosed\n---\n# H\n"); assert read_front_matter(p) == {}
    q = tmp_path / "c.md"; q.write_text("---\n- just\n- a list\n---\n"); assert read_front_matter(q) == {}


def test_resolve_fonts_prepends_doc_fonts():
    t = get_template("concourse")
    out = resolve_fonts({"fonts": {"body": ["Zed"]}}, t)
    assert out["body"][0] == "Zed"
    assert resolve_fonts({}, t)["body"]


def _pandocs():
    cands = ["/Applications/quarto/bin/tools/aarch64/pandoc", "/opt/homebrew/bin/pandoc", shutil.which("pandoc")]
    return [c for c in dict.fromkeys(cands) if c and Path(c).exists()]


@pytest.mark.skipif(not _pandocs(), reason="no pandoc")
@pytest.mark.parametrize("fonts,options", [
    ({"body": ["EB Garamond", "Libertinus Serif"], "code": ["Menlo"]}, {"accent": "red"}),
    ({}, {}),
])
def test_show_partial_renders_in_each_pandoc(tmp_path, fonts, options):
    src = tmp_path / "d.md"; src.write_text("hello")
    with stage(src, get_template("concourse"), fonts, options) as s:
        tpl = tmp_path / "t.txt"
        tpl.write_text(s.show_partial.read_text(encoding="utf-8") + "\n$body$\n", encoding="utf-8")
        for pandoc in _pandocs():
            out = subprocess.run(
                [pandoc, str(src), "-t", "typst", "--template", str(tpl),
                 "--metadata-file", str(s.meta_file), "-V", "title=T"],
                capture_output=True, text=True, check=True).stdout
            assert "#show: typeset-doc.with(" in out
            assert "title: [T]" in out
            if fonts:
                assert '"EB Garamond","Libertinus Serif",' in out
                assert '"accent": "red",' in out
            else:
                assert "fonts: (:)" in out and "options: (:)" in out
