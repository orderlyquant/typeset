from datetime import date

import pytest

from typeset.engines import find_engines
from typeset.newdoc import new_document, slugify
from typeset.render import render
from typeset.stage import read_front_matter
from typeset.templates import UnknownTemplateError

D = date(2026, 12, 12)


def test_slugify():
    assert slugify("Q4 Attribution: Ávila & Co.") == "q4-attribution-avila-co"


def test_slugify_empty():
    assert slugify("!!!") == "untitled"


def test_new_md_name_and_front_matter(tmp_path):
    p = new_document("Advent reflections", directory=tmp_path, today=D)
    assert p.name == "2026-12-12_advent-reflections.md"
    fm = read_front_matter(p)
    assert (fm["title"], fm["author"], fm["template"]) == ("Advent reflections", "Brandon Farr", "concourse")
    assert list(fm)[:4] == ["title", "author", "date", "template"]
    assert "# fonts: { body:" in p.read_text(encoding="utf-8")


def test_new_qmd_python_chunk(tmp_path):
    p = new_document("Q4 attribution", kind="qmd", lang="python", directory=tmp_path, today=D)
    assert p.suffix == ".qmd" and "```{python}" in p.read_text(encoding="utf-8") and read_front_matter(p)["template"] == "report"


def test_new_qmd_r_chunk(tmp_path):
    p = new_document("Q4", kind="qmd", directory=tmp_path, today=D)
    assert "```{r}\n#| label: setup\n#| include: false\nlibrary(tidyverse)\n```" in p.read_text(encoding="utf-8")


def test_never_overwrites(tmp_path):
    new_document("X", directory=tmp_path, today=D)
    with pytest.raises(FileExistsError):
        new_document("X", directory=tmp_path, today=D)


def test_unknown_template_and_kind(tmp_path):
    with pytest.raises(UnknownTemplateError):
        new_document("X", template="nope", directory=tmp_path)
    with pytest.raises(ValueError):
        new_document("X", kind="doc", directory=tmp_path)


def test_new_md_renders(tmp_path):
    e = find_engines()
    if not (e.quarto or (e.pandoc and (e.typst_cli or e.typst_py))):
        pytest.skip("no render engine available")
    assert render(new_document("Round trip", directory=tmp_path)).pdf.exists()
