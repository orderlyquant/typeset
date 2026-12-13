import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import copy_sample
from typeset.config import REPO_ROOT
from typeset.engines import Engines, find_engines
from typeset.pdffonts import embedded_fonts, unlisted_fonts
from typeset.render import RenderError, render


def test_renders_features(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    r = render(src, engine=engine)
    assert r.pdf == src.with_suffix(".pdf") and r.pdf.stat().st_size > 0
    assert r.engine == engine
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dot.png", "features.md", "features.pdf"]


def test_keep_typ(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    render(src, engine=engine, keep_typ=True)
    assert src.with_suffix(".typ").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "dot.png", "features.md", "features.pdf", "features.typ"]


def test_path_with_spaces_and_accents(engine, tmp_path):
    d = tmp_path / "Robot Assistant" / "Ávila retreat"
    d.mkdir(parents=True)
    src = copy_sample("features.md", d)
    assert render(src, engine=engine).pdf.exists()


def test_obsidian_properties(engine, tmp_path):
    assert render(copy_sample("obsidian.md", tmp_path), engine=engine).pdf.exists()


def test_failure_leaves_no_clutter(engine, tmp_path):
    src = tmp_path / "bad.md"
    src.write_text("# x\n\n```{=typst}\n#let broken = (\n```\n")
    with pytest.raises(RenderError) as exc:
        render(src, engine=engine)
    assert exc.value.log
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bad.md"]


def test_ci_fonts_are_listed(engine, tmp_path):  # Concourse absent in CI
    r = render(copy_sample("features.md", tmp_path), engine=engine)
    assert r.warnings == []


def _system_font_covers_rare_glyph(workdir) -> bool:
    """True if some installed font draws U+1F701 (embedded fonts differ with and without system fonts)."""
    try:
        import typst
    except ImportError:
        return True  # cannot probe; let the test assert
    from typeset.pdffonts import embedded_fonts
    workdir.mkdir(parents=True, exist_ok=True)
    doc = workdir / "probe.typ"
    doc.write_text("\U0001F701", encoding="utf-8")
    with_sys, without_sys = workdir / "with.pdf", workdir / "without.pdf"
    typst.compile(str(doc), output=str(with_sys))
    typst.compile(str(doc), output=str(without_sys), ignore_system_fonts=True)
    return embedded_fonts(with_sys) != embedded_fonts(without_sys)


def test_rare_glyph_warns(engine, tmp_path):
    if not _system_font_covers_rare_glyph(tmp_path / "probe"):
        pytest.skip("no installed font covers U+1F701, so no unlisted font gets embedded")
    r = render(copy_sample("rare-glyph.md", tmp_path), engine=engine)
    assert any("not in your preference list" in w for w in r.warnings)


def test_template_precedence(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr("typeset.render.get_template", lambda n: seen.append(n) or (_ for _ in ()).throw(KeyError))
    src = tmp_path / "a.md"
    src.write_text("---\ntemplate: equity\n---\nx\n")
    for arg in ("report", None):
        with pytest.raises(KeyError):
            render(src, template=arg)
    src.write_text("x\n")
    with pytest.raises(KeyError):
        render(src)
    assert seen == ["report", "equity", "concourse"]


def test_unlisted_matching():
    chains = {"body": ["Concourse T3", "Source Serif 4"], "math": ["New Computer Modern Math"]}
    assert unlisted_fonts(
        {"ConcourseT3-Bold", "SourceSerif4-Regular", "NewCMMath-Regular", "AppleColorEmoji"}, chains
    ) == {"AppleColorEmoji"}


def _cli(*args):
    return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "render.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_cli_prints_pdf_path(engine, tmp_path):
    src = copy_sample("rare-glyph.md", tmp_path)
    r = _cli(str(src), "--engine", engine)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert lines[0] == str(src.with_suffix(".pdf"))
    assert any(line.startswith("Warning: ") for line in lines[1:])


def test_cli_unknown_template_exits_1(tmp_path):
    src = tmp_path / "a.md"
    src.write_text("x\n")
    r = _cli(str(src), "--template", "nope")
    assert r.returncode == 1
    assert "Unknown template 'nope'" in r.stderr


def test_cli_render_error_exits_1(engine, tmp_path):
    src = tmp_path / "bad.md"
    src.write_text("# x\n\n```{=typst}\n#let broken = (\n```\n")
    r = _cli(str(src), "--engine", engine)
    assert r.returncode == 1
    assert r.stderr.strip()


def test_render_error_str_includes_log_tail():
    log = "\n".join(f"line {i}" for i in range(1, 101))
    text = str(RenderError("Quarto render failed (exit 1)", log))
    assert text.startswith("Quarto render failed (exit 1)\n")
    assert "line 100" in text and "line 61" in text and "line 60\n" not in text  # the last 40 lines
    assert "60 earlier lines" in text
    assert RenderError("x", log).message == "x"
    assert str(RenderError("No log here")) == "No log here"


def test_render_error_str_short_log_is_whole():
    assert str(RenderError("Pandoc failed (exit 64)", "a\nb")) == "Pandoc failed (exit 64)\na\nb"


def test_cli_render_error_prints_message_once_then_full_log(engine, tmp_path):
    src = tmp_path / "bad.md"
    src.write_text("# x\n\n```{=typst}\n#let broken = (\n```\n", encoding="utf-8")
    r = _cli(str(src), "--engine", engine)
    assert r.returncode == 1
    first, _, rest = r.stderr.partition("\n")
    assert first.startswith("Error: ") and first.endswith(")")  # "... failed (exit N)", no log on this line
    assert "unclosed delimiter" in rest
    assert r.stderr.count("unclosed delimiter") == 1  # the log is not printed twice

def test_keeps_existing_quarto_folders(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    for d in ("features_files", ".quarto"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "mine.txt").write_text("keep")
    render(src, engine=engine)
    assert (tmp_path / "features_files" / "mine.txt").exists()
    assert (tmp_path / ".quarto" / "mine.txt").exists()


def test_pandoc_with_typst_module(tmp_path, monkeypatch):
    pytest.importorskip("typst")
    real = find_engines()
    if not real.pandoc:
        pytest.skip("Pandoc not available")
    monkeypatch.setattr("typeset.render.find_engines",
                        lambda: Engines(None, real.pandoc, None, True))
    src = copy_sample("features.md", tmp_path)
    r = render(src, engine="pandoc")
    assert r.pdf.stat().st_size > 0 and r.warnings == []
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dot.png", "features.md", "features.pdf"]
    bad = tmp_path / "bad.md"
    bad.write_text("# x\n\n```{=typst}\n#let broken = (\n```\n")
    with pytest.raises(RenderError) as exc:
        render(bad, engine="pandoc")
    assert "unclosed delimiter" in exc.value.log


def test_front_matter_template_key(engine, tmp_path):
    # Quarto reads a top-level `template:` as a Pandoc template path unless overridden.
    src = tmp_path / "t.md"
    src.write_text("---\ntitle: T\ntemplate: equity\n---\n\nHello\n")
    render(src, engine=engine, keep_typ=True)
    assert "Equity" in src.with_suffix(".typ").read_text(encoding="utf-8")


def test_kept_typ_compiles_from_its_own_folder(engine, tmp_path):
    if not shutil.which("typst"):
        pytest.skip("no typst CLI")
    src = copy_sample("features.md", tmp_path)
    render(src, engine=engine, keep_typ=True)
    out = tmp_path / "again.pdf"
    # Default root = the .typ's folder, as when a user opens the kept file.
    r = subprocess.run(["typst", "compile", "--font-path", str(REPO_ROOT / "fonts"), "features.typ", out.name],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert out.stat().st_size > 0


def test_filters_and_byline_in_kept_typ(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    render(src, engine=engine, keep_typ=True)
    typ = src.with_suffix(".typ").read_text(encoding="utf-8")
    assert "attribution: [Src, Doc]" in typ          # quote-attribution filter
    assert "#landscape[" in typ                      # landscape filter
    assert "[[" not in typ and "the alias" in typ    # wikilinks filter
    assert "title: [Feature Sampler]" in typ
    assert "author: [Test Author]" in typ
    assert "date: [2026-12-12]" in typ


def _concourse_installed() -> bool:
    """True if Typst can see an installed font named Concourse T3 (False when we cannot probe)."""
    e = find_engines()
    cmd = [e.typst_cli, "fonts"] if e.typst_cli else [e.quarto, "typst", "fonts"] if e.quarto else None
    if not cmd:
        return False
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return any(line.strip() == "Concourse T3" for line in out.stdout.splitlines())


@pytest.mark.skipif(not os.environ.get("CI") and _concourse_installed(),
                    reason="Concourse T3 is installed here, so Source Serif 4 is not the font in use")
def test_source_serif_is_embedded_without_concourse(engine, tmp_path):
    r = render(copy_sample("features.md", tmp_path), engine=engine)
    fonts = embedded_fonts(r.pdf)
    assert any(f.startswith("SourceSerif4") for f in fonts), fonts


def _fake_drives(monkeypatch, doc_dir: Path, doc_drive: str):
    """Make typeset.stage._relpath behave like ntpath across drives: the skill checkout is on D:,
    `doc_dir` on `doc_drive`, everything else (the system temp folder) on C:."""
    real = os.path.relpath
    repo, docs = REPO_ROOT.resolve(), doc_dir.resolve()

    def drive(p) -> str:
        p = Path(p).resolve()
        if p == repo or repo in p.parents:
            return "D:"
        if p == docs or docs in p.parents:
            return doc_drive
        return "C:"

    def relpath(path, start):
        if drive(path) != drive(start):
            raise ValueError(f"path is on mount '{drive(path)}', start on mount '{drive(start)}'")
        return real(path, start)

    monkeypatch.setattr("typeset.stage._relpath", relpath)


@pytest.mark.parametrize("doc_drive", ["C:", "H:"])  # docs beside the temp folder, or on their own drive
def test_quarto_renders_when_skill_is_on_another_drive(tmp_path, monkeypatch, doc_drive):
    if not find_engines().quarto:
        pytest.skip("Quarto 1.8+ not available")
    d = tmp_path / "notes"
    src = copy_sample("features.md", d)
    _fake_drives(monkeypatch, d, doc_drive)
    r = render(src, engine="quarto")
    assert r.pdf == src.with_suffix(".pdf") and r.pdf.stat().st_size > 0
    assert r.warnings == []  # the bundled fonts were found through the copied font folder
    assert sorted(p.name for p in d.iterdir()) == ["dot.png", "features.md", "features.pdf"]
