"""Render safety: pre-existing .typ files, page-break pitfalls, Quarto projects, fonts input."""
import shutil

import pytest

from conftest import copy_sample, needs_quarto_and_r, pdf_text  # noqa: F401
from typeset.pdffonts import embedded_fonts
from typeset.render import RenderError, check_page_breaks, locate_pdf, render

MINE = b"// my hand-written typst\r\n#set page(width: 3cm)\n\xc3\xa9\n"
BAD = "# x\n\n```{=typst}\n#let broken = (\n```\n"


def _plant(src):
    typ = src.with_suffix(".typ")
    typ.write_bytes(MINE)
    return typ


def test_existing_typ_survives(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    typ = _plant(src)
    render(src, engine=engine)
    assert typ.read_bytes() == MINE
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dot.png", "features.md", "features.pdf", "features.typ"]


def test_existing_typ_survives_keep_typ(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    typ = _plant(src)
    r = render(src, engine=engine, keep_typ=True)
    assert typ.read_bytes() == MINE
    kept = tmp_path / "features.typeset.typ"
    assert r.typ == kept and "typeset-doc" in kept.read_text(encoding="utf-8")
    assert not (tmp_path / "features.typ.typeset-bak").exists()


def test_keep_typ_without_existing_typ_keeps_plain_name(engine, tmp_path):
    src = copy_sample("features.md", tmp_path)
    r = render(src, engine=engine, keep_typ=True)
    assert r.typ == src.with_suffix(".typ") and r.typ.exists()
    assert not (tmp_path / "features.typeset.typ").exists()


@pytest.mark.parametrize("keep", [False, True])
def test_existing_typ_restored_when_render_fails(engine, tmp_path, keep):
    src = tmp_path / "bad.md"
    src.write_text(BAD)
    typ = _plant(src)
    with pytest.raises(RenderError):
        render(src, engine=engine, keep_typ=keep)
    assert typ.read_bytes() == MINE
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bad.md", "bad.typ"]


def test_stale_backup_is_not_clobbered(tmp_path):
    src = tmp_path / "a.md"
    src.write_text("x\n")
    _plant(src)
    bak = tmp_path / "a.typ.typeset-bak"
    bak.write_text("older")
    with pytest.raises(RenderError, match="typeset-bak"):
        render(src)
    assert bak.read_text() == "older" and src.with_suffix(".typ").read_bytes() == MINE


# --- I1: fonts front matter -------------------------------------------------

def _fm(tmp_path, fm, body="Hello\n"):
    src = tmp_path / "f.md"
    src.write_text(f"---\ntitle: T\n{fm}\n---\n\n{body}", encoding="utf-8")
    return src


def test_string_font_override_embeds_font(engine, tmp_path):
    r = render(_fm(tmp_path, "fonts: {body: Source Serif 4}"), engine=engine)
    assert any(f.startswith("SourceSerif4") for f in embedded_fonts(r.pdf))


def test_empty_fonts_renders(engine, tmp_path):
    assert render(_fm(tmp_path, "fonts:"), engine=engine).pdf.exists()


@pytest.mark.parametrize("fm", ["fonts: EB Garamond", "fonts: [a, b]"])
def test_non_mapping_fonts_is_clean_error(tmp_path, fm):
    with pytest.raises(RenderError, match=r"fonts: \{body: \"Font Name\"\}"):
        render(_fm(tmp_path, fm))


# --- I2: page-break guard ---------------------------------------------------

def test_page_break_guard_reports_line(tmp_path):
    src = tmp_path / "p.md"
    src.write_text("---\ntitle: T\n---\n\nText\n\n---\n# Next\n", encoding="utf-8")
    with pytest.raises(RenderError, match=r"line 7.*blank line after '---'"):
        render(src)
    assert src.read_text(encoding="utf-8").endswith("---\n# Next\n")  # never rewritten


@pytest.mark.parametrize("text", [
    "---\ntitle: T\n---\n\nText\n\n---\n\n# Next\n",             # proper page break
    "---\ntitle: T\n---\nText\n",                                # front matter only
    "Text\n\n```\n\n---\ncode\n```\n",                           # inside a fence
    "Heading\n---\nText\n",                                      # setext heading
    "Text\n\n---\n",                                             # trailing rule
])
def test_page_break_guard_allows(text):
    assert check_page_breaks(text) is None


def test_page_break_guard_no_front_matter_and_crlf():
    assert check_page_breaks("Text\r\n\r\n---\r\n# Next\r\n") == 3
    assert check_page_breaks("---\n# Next\n") == 1


# --- I3: Quarto project output-dir -----------------------------------------

def test_locate_pdf_beside_source(tmp_path):
    src = tmp_path / "d.md"
    src.write_text("x")
    (tmp_path / "d.pdf").write_text("pdf")
    assert locate_pdf(src, "quarto") == tmp_path / "d.pdf"


def test_locate_pdf_in_project_output_dir(tmp_path):
    (tmp_path / "_quarto.yml").write_text("project:\n  output-dir: _out\n")
    src = tmp_path / "notes" / "d.md"
    src.parent.mkdir()
    src.write_text("x")
    out = tmp_path / "_out" / "notes" / "d.pdf"
    out.parent.mkdir(parents=True)
    out.write_text("pdf")
    assert locate_pdf(src, "quarto") == out


def test_locate_pdf_missing_names_quarto_yml(tmp_path):
    (tmp_path / "_quarto.yml").write_text("project:\n  output-dir: _out\n")
    src = tmp_path / "notes" / "d.md"
    src.parent.mkdir()
    src.write_text("x")
    with pytest.raises(RenderError, match="_quarto.yml") as exc:
        locate_pdf(src, "quarto")
    assert str(tmp_path / "_quarto.yml") in str(exc.value)


def test_locate_pdf_missing_without_project(tmp_path):
    src = tmp_path / "d.md"
    src.write_text("x")
    with pytest.raises(RenderError, match="was not written"):
        locate_pdf(src, "pandoc")


def test_render_in_quarto_project_with_output_dir(tmp_path):
    from conftest import _engines
    if not _engines().quarto:
        pytest.skip("Quarto 1.8+ not available")
    (tmp_path / "_quarto.yml").write_text("project:\n  output-dir: _out\n")
    src = copy_sample("features.md", tmp_path / "notes")
    r = render(src, engine="quarto")
    assert r.pdf == tmp_path / "_out" / "notes" / "features.pdf" and r.pdf.stat().st_size > 0


# --- M5: template-options ---------------------------------------------------

@pytest.mark.parametrize("key", ["template-options", "options"])
def test_template_options_reach_the_template(engine, tmp_path, key):
    src = _fm(tmp_path, f"{key}: {{zzkey: yyval}}")
    render(src, engine=engine, keep_typ=True)
    assert '"zzkey": "yyval"' in src.with_suffix(".typ").read_text(encoding="utf-8")


def test_template_options_wins_over_alias(engine, tmp_path):
    src = _fm(tmp_path, "options: {k: old}\ntemplate-options: {k: new}")
    render(src, engine=engine, keep_typ=True)
    typ = src.with_suffix(".typ").read_text(encoding="utf-8")
    assert '"k": "new"' in typ and '"old"' not in typ


def test_locate_pdf_website_project_default_dir(tmp_path):
    (tmp_path / "_quarto.yml").write_text("project:\n  type: website\n")
    src = tmp_path / "notes" / "d.md"
    src.parent.mkdir()
    src.write_text("x")
    out = tmp_path / "_site" / "notes" / "d.pdf"
    out.parent.mkdir(parents=True)
    out.write_text("pdf")
    assert locate_pdf(src, "quarto") == out


def test_locate_pdf_project_without_output_dir_names_quarto_yml(tmp_path):
    (tmp_path / "_quarto.yml").write_text("project:\n  type: default\n")
    src = tmp_path / "d.md"
    src.write_text("x")
    with pytest.raises(RenderError, match="_quarto.yml"):
        locate_pdf(src, "quarto")


def test_render_in_website_project_without_output_dir(tmp_path):
    from conftest import _engines
    if not _engines().quarto:
        pytest.skip("Quarto 1.8+ not available")
    (tmp_path / "_quarto.yml").write_text("project:\n  type: website\n")
    src = copy_sample("features.md", tmp_path / "notes")
    r = render(src, engine="quarto")
    assert r.pdf.is_file() and r.pdf.name == "features.pdf"
