"""Quarto and Pandoc must produce the same document from the same source."""
import shutil
import subprocess

import pytest

from conftest import copy_sample, needs_both_engines, normalize_ws, pdf_text
from typeset.config import REPO_ROOT
from typeset.pdffonts import embedded_fonts
from typeset.render import render


@needs_both_engines
def test_md_parity(tmp_path):
    a = render(copy_sample("features.md", tmp_path / "q"), engine="quarto").pdf
    b = render(copy_sample("features.md", tmp_path / "p"), engine="pandoc").pdf
    assert normalize_ws(pdf_text(a)) == normalize_ws(pdf_text(b))
    assert embedded_fonts(a) == embedded_fonts(b)


@needs_both_engines
def test_report_family_parity(tmp_path):
    a = render(copy_sample("parity.md", tmp_path / "q"), engine="quarto").pdf
    b = render(copy_sample("parity.md", tmp_path / "p"), engine="pandoc").pdf
    text = normalize_ws(pdf_text(a))
    assert text == normalize_ws(pdf_text(b))
    assert "Table 1: Captioned without a label" in text  # Quarto keeps it; the uncaptioned table takes no number
    assert text.endswith(" 1")  # report family: page number in the footer


@needs_both_engines
@pytest.mark.skipif(not shutil.which("typst"), reason="needs the typst CLI")
@pytest.mark.parametrize("sample", ["features.md", "parity.md"])
def test_same_layout(tmp_path, sample):
    """Compiled by one typst, each engine's .typ draws identical pages (layout, not just text)."""
    pages = {}
    for e in ("quarto", "pandoc"):
        src = copy_sample(sample, tmp_path / e)
        render(src, engine=e, keep_typ=True)
        subprocess.run(["typst", "compile", "--font-path", str(REPO_ROOT / "fonts"), src.with_suffix(".typ").name,
                        "page-{p}.png", "--ppi", "50"], cwd=src.parent, check=True, capture_output=True)
        pages[e] = [p.read_bytes() for p in sorted(src.parent.glob("page-*.png"))]
    assert len(pages["quarto"]) == len(pages["pandoc"])
    for n, (a, b) in enumerate(zip(pages["quarto"], pages["pandoc"]), 1):
        assert a == b, f"page {n} differs"
