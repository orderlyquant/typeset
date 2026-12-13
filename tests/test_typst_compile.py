"""Compile every template with every available Typst compiler (0.13 via Quarto, 0.14+ system/pip)."""
import platform
import shutil
import subprocess
from pathlib import Path

import pytest

from typeset.config import REPO_ROOT, load_fonts_config, merge_fonts
from typeset.templates import bundle_template, discover_templates, fonts_to_typst

FONT_DIR = REPO_ROOT / "fonts"

BODY = r"""
= A Heading

Some body text with a footnote.#footnote[The note text.] And a #link("https://example.com")[link].

#quote(block: true, attribution: [Someone, Somewhere])[A quoted passage.]

#quote(block: true)[A quote without attribution.]

#figure(
  align(center)[#table(
    columns: 2,
    align: (auto, right,),
    table.header([Name], [Value],),
    table.hline(),
    [Alpha], [1,234.50],
    [Beta], [17.00],
    table.hline(),
  )],
  kind: table,
  caption: [A table.],
)

```r
x <- 1:10 |> mean()
```

$ sum_(i=1)^n i = (n(n+1))/2 $

#horizontalrule

#landscape[
  Wide content on a flipped page.
]
"""


def _quarto_typst():
    quarto = shutil.which("quarto")
    if not quarto:
        return None
    bin_dir = Path(quarto).resolve().parent
    exe = "typst.exe" if platform.system() == "Windows" else "typst"
    machine = platform.machine().lower()
    preferred = "aarch64" if machine in ("arm64", "aarch64") else "x86_64"
    for arch in (preferred, "aarch64", "x86_64"):
        candidate = bin_dir / "tools" / arch / exe
        if candidate.is_file():
            return str(candidate)
    return None


def _cli_compiler(exe):
    def compile_(doc, out):
        result = subprocess.run(
            [exe, "compile", "--font-path", str(FONT_DIR), str(doc), str(out)],
            capture_output=True, text=True, encoding="utf-8",
        )
        assert result.returncode == 0, result.stderr
    return compile_


def _get_compiler(kind):
    if kind == "system":
        exe = shutil.which("typst")
        return _cli_compiler(exe) if exe else None
    if kind == "quarto":
        exe = _quarto_typst()
        return _cli_compiler(exe) if exe else None
    try:
        import typst
    except ImportError:
        return None

    def compile_(doc, out):
        typst.compile(str(doc), output=str(out), font_paths=[str(FONT_DIR)])
    return compile_


@pytest.mark.parametrize("compiler", ["system", "quarto", "pip"])
@pytest.mark.parametrize("name", ["concourse", "equity", "report"])
def test_template_compiles(name, compiler, tmp_path):
    compile_ = _get_compiler(compiler)
    if compile_ is None:
        pytest.skip(f"{compiler} typst not available")
    template = discover_templates()[name]
    fonts = merge_fonts(load_fonts_config(), template.fonts)
    source = (
        bundle_template(template)
        + "\n#show: typeset-doc.with(title: [T], subtitle: [S], author: [A], date: [D], "
        + f"fonts: {fonts_to_typst(fonts)})\n"
        + BODY
    )
    doc = tmp_path / "doc.typ"
    doc.write_text(source, encoding="utf-8")
    out = tmp_path / "doc.pdf"
    compile_(doc, out)
    assert out.is_file() and out.stat().st_size > 0
