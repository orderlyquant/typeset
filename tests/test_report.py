from conftest import copy_sample, needs_quarto_and_r, pdf_text
from typeset.render import render


@needs_quarto_and_r
def test_report_qmd(tmp_path):
    r = render(copy_sample("report.qmd", tmp_path))
    assert r.engine == "quarto" and r.warnings == []
    assert "Figure 1" in pdf_text(r.pdf)
    assert sorted(p.name for p in r.pdf.parent.iterdir()) == ["report.pdf", "report.qmd"]  # Quarto's report_files/ removed
