"""Compile every template with every available Typst compiler (0.13 via Quarto, 0.14+ system/pip)."""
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
    """argv prefix for Quarto's bundled Typst (0.13), or None.

    Ask Quarto itself (`quarto typst ...`) rather than guessing its install layout, which
    differs between macOS/Linux (bin/tools/<arch>/typst) and Windows.
    """
    quarto = shutil.which("quarto")
    if not quarto:
        return None
    try:
        probe = subprocess.run([quarto, "typst", "--version"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    # Quarto prints the passthrough version on stderr
    seen = (probe.stdout or "") + (probe.stderr or "")
    return [quarto, "typst"] if probe.returncode == 0 and "typst" in seen else None


def _cli_compiler(argv):
    def compile_(doc, out):
        result = subprocess.run(
            [*argv, "compile", "--font-path", str(FONT_DIR), str(doc), str(out)],
            capture_output=True, text=True, encoding="utf-8",
        )
        assert result.returncode == 0, result.stderr
    return compile_


def _get_compiler(kind):
    if kind == "system":
        exe = shutil.which("typst")
        return _cli_compiler([exe]) if exe else None
    if kind == "quarto":
        argv = _quarto_typst()
        return _cli_compiler(argv) if argv else None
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
