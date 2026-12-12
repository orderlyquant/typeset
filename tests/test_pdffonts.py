import shutil
import subprocess

import pytest

from typeset.pdffonts import embedded_fonts, unlisted_fonts

FAKE_PDF = (
    b"%PDF-1.7\n"
    b"1 0 obj << /Type /Font /Subtype /Type0 /BaseFont /ABCDEF+ConcourseT3-Bold-Identity-H >> endobj\n"
    b"2 0 obj << /Type /Font /BaseFont /ABCDEF+ConcourseT3-Bold >> endobj\n"
    b"3 0 obj << /Type /Font /BaseFont/QWERTY+Source#20Serif >> endobj\n"
    b"4 0 obj << /Type /Font /BaseFont /Helvetica >> endobj\n"
    b"%%EOF\n"
)


def test_embedded_fonts_strips_prefix_and_suffix(tmp_path):
    pdf = tmp_path / "f.pdf"
    pdf.write_bytes(FAKE_PDF)
    assert embedded_fonts(pdf) == {"ConcourseT3-Bold", "Source Serif", "Helvetica"}


@pytest.mark.skipif(shutil.which("typst") is None, reason="no typst CLI")
def test_embedded_fonts_real_pdf(tmp_path):
    doc = tmp_path / "d.typ"
    doc.write_text('#set text(font: "Libertinus Serif")\nHello *bold* $x^2$\n', encoding="utf-8")
    subprocess.run(["typst", "compile", str(doc), str(tmp_path / "d.pdf")], check=True)
    found = embedded_fonts(tmp_path / "d.pdf")
    assert any(f.startswith("LibertinusSerif") for f in found)
    assert not any("+" in f or f.endswith("-Identity-H") for f in found)


def test_unlisted_ignores_case_spaces_hyphens():
    assert unlisted_fonts({"dejavusansmono-Bold", "LibertinusSerif-Italic"},
                          {"code": ["DejaVu Sans Mono"], "body": ["Libertinus-Serif"]}) == set()


def test_unlisted_empty():
    assert unlisted_fonts(set(), {"body": ["A"]}) == set()
    assert unlisted_fonts({"Foo"}, {}) == {"Foo"}
