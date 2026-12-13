import shutil
import subprocess
from pathlib import Path

import pytest

FILTERS = Path(__file__).resolve().parent.parent / "wrappers" / "filters"


def _pandoc_cmd():
    exe = shutil.which("pandoc")
    if exe:
        return [exe]
    quarto = shutil.which("quarto")
    if quarto:
        return [quarto, "pandoc"]
    try:
        import pypandoc

        return [pypandoc.get_pandoc_path()]
    except Exception:
        return None


PANDOC = _pandoc_cmd()
pytestmark = pytest.mark.skipif(PANDOC is None, reason="no pandoc available")


def typst(md, filt):
    res = subprocess.run(
        [*PANDOC, "-f", "markdown", "-t", "typst",
         "--lua-filter", str(FILTERS / f"{filt}.lua")],
        input=md, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return res.stdout


def test_attribution_split():
    out = typst("> Quote line\n> — Src, Doc\n", "quote-attribution")
    assert "attribution: [Src, Doc]" in out and "Quote line" in out
    content = out.split("attribution: [", 1)[1].split("]", 1)[1]
    assert "—" not in content and "---" not in content and "Src" not in content


def test_attribution_own_paragraph():
    out = typst("> Para one\n>\n> — Src\n", "quote-attribution")
    assert "attribution: [Src]" in out and "Para one" in out


def test_quote_without_attribution_unchanged():
    assert "attribution" not in typst("> Just a quote\n", "quote-attribution")


def test_landscape_div():
    out = typst("::: {.landscape}\nWide\n:::\n", "landscape")
    assert out.strip().startswith("#landscape[") and out.strip().endswith("]")


def test_wikilink_plain_and_alias():
    out = typst("See [[Note One]] and [[Target|the alias]].\n", "wikilinks")
    assert "Note One" in out and "the alias" in out and "[[" not in out and "Target" not in out
