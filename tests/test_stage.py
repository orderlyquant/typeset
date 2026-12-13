import shutil
import subprocess
import warnings
from pathlib import Path

import pytest
import yaml

from typeset.config import load_fonts_config
from typeset.stage import options_to_typst, read_front_matter, resolve_fonts, stage
from typeset.templates import bundle_template, fonts_to_typst, get_template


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


def test_rel_from_doc_copies_what_is_on_another_drive(tmp_path, monkeypatch):
    """A file or folder with no relative path from the document (another drive) is copied into staging."""
    import os
    docs, other = tmp_path / "docs", tmp_path / "other"
    docs.mkdir(); (other / "fonts").mkdir(parents=True)
    (other / "f.lua").write_text("-- é", encoding="utf-8")
    (other / "fonts" / "a.otf").write_bytes(b"font")
    src = docs / "d.md"; src.write_text("# x", encoding="utf-8")
    real = os.path.relpath

    def relpath(path, start):
        if other in Path(path).parents:
            raise ValueError("path is on mount 'D:', start on mount 'C:'")
        return real(path, start)

    monkeypatch.setattr("typeset.stage._relpath", relpath)
    with stage(src, get_template("concourse"), load_fonts_config(), {}) as s:
        rel = s.rel_from_doc(other / "f.lua")
        assert not Path(rel).is_absolute() and "\\" not in rel
        assert (docs / rel).read_text(encoding="utf-8") == "-- é"
        assert s.rel_from_doc(other / "f.lua") == rel  # copied once
        fonts = s.rel_from_doc(other / "fonts")
        assert (docs / fonts / "a.otf").read_bytes() == b"font"
        assert s.dir.resolve() in (docs / rel).resolve().parents
        d = s.dir
    assert not d.exists()


def test_stage_files_and_relative_paths(tmp_path):
    src = tmp_path / "d.md"; src.write_text("# x")
    t = get_template("concourse")
    with stage(src, t, {"body": ["A", "B"]}, {"k": "v"}) as s:
        assert s.template_partial.read_text(encoding="utf-8") == bundle_template(t)
        assert "typeset-doc.with" in s.show_partial.read_text(encoding="utf-8")
        meta = yaml.safe_load(s.meta_file.read_text(encoding="utf-8"))
        assert "typeset-fonts-typst" in meta and "typeset-options-typst" in meta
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
    """(label, argv) for every available Pandoc; Quarto's bundled one is located via quarto."""
    found = []
    if shutil.which("pandoc"):
        found.append(("system", [shutil.which("pandoc")]))
    if shutil.which("quarto"):
        probe = subprocess.run(["quarto", "pandoc", "--version"], capture_output=True, text=True,
                               encoding="utf-8")
        if probe.returncode == 0:
            found.append(("quarto", ["quarto", "pandoc"]))
    return found


SPECIAL = 'Foo_Bar *x* "q" \\ #h `t` ``u``'


@pytest.mark.skipif(not _pandocs(), reason="no pandoc available")
@pytest.mark.parametrize("fonts,options", [
    ({"body": ["EB Garamond", "Libertinus Serif"], "code": ["Menlo"]}, {"accent": "red"}),
    ({"body": [SPECIAL]}, {"k_1": SPECIAL}),
    ({}, {}),
])
def test_show_partial_renders_in_each_pandoc(tmp_path, fonts, options):
    engines = _pandocs()
    if not any(label == "quarto" for label, _ in engines):
        warnings.warn("Quarto's bundled Pandoc not available; only system pandoc exercised")
    src = tmp_path / "d.md"; src.write_text("hello")
    with stage(src, get_template("concourse"), fonts, options) as s:
        tpl = tmp_path / "t.txt"
        tpl.write_text(s.show_partial.read_text(encoding="utf-8") + "\n$body$\n", encoding="utf-8")
        for _, argv in engines:
            out = subprocess.run(
                argv + [str(src), "-t", "typst", "--template", str(tpl),
                        "--metadata-file", str(s.meta_file), "-V", "title=T"],
                capture_output=True, text=True, encoding="utf-8", check=True).stdout
            assert "#show: typeset-doc.with(" in out
            assert "title: [T]" in out
            assert f"fonts: {fonts_to_typst(fonts)}," in out
            assert f"options: {options_to_typst(options)}," in out


@pytest.mark.skipif(shutil.which("typst") is None, reason="no typst CLI")
def test_special_chars_compile(tmp_path):
    pandocs = _pandocs()
    if not pandocs:
        pytest.skip("no pandoc available")
    pandoc_argv = pandocs[0][1]
    src = tmp_path / "d.md"; src.write_text("hello")
    with stage(src, get_template("concourse"), {"body": [SPECIAL]}, {"k": SPECIAL}) as s:
        tpl = tmp_path / "t.txt"
        tpl.write_text(s.show_partial.read_text(encoding="utf-8") + "\n$body$\n", encoding="utf-8")
        out = subprocess.run(
            pandoc_argv + [str(src), "-t", "typst", "--template", str(tpl), "--metadata-file", str(s.meta_file)],
            capture_output=True, text=True, encoding="utf-8", check=True).stdout
    (tmp_path / "o.typ").write_text(bundle_template(get_template("concourse")) + "\n" + out, encoding="utf-8")
    r = subprocess.run(["typst", "compile", str(tmp_path / "o.typ"), str(tmp_path / "o.pdf")],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
