import os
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


def _image_paths(md, *args, env=None):
    res = subprocess.run(
        [*PANDOC, "-f", "markdown", "-t", "typst", *args,
         "--lua-filter", str(FILTERS.parent / "pandoc-image-paths.lua")],
        input=md, capture_output=True, text=True, encoding="utf-8", check=True, env=env,
    )
    return res.stdout


def test_image_paths_read_doc_dir_from_metadata():
    # Metadata, not an environment variable: Lua's os.getenv returns the ANSI code page on Windows,
    # which mangles a folder such as "Ávila retreat".
    env = {k: v for k, v in os.environ.items() if k != "TYPESET_DOC_DIR"}
    out = _image_paths("![](dot.png) ![](sub\\x.png) ![](/abs.png) ![](https://e.x/y.png)\n",
                       "-M", "typeset-doc-dir=/Users/me/Ávila retreat/", env=env)
    assert 'image("/Users/me/Ávila retreat/dot.png"' in out
    assert 'image("/Users/me/Ávila retreat/sub/x.png"' in out
    assert 'image("/abs.png"' in out and "https://e.x/y.png" in out


def test_image_paths_without_doc_dir_leave_images_alone():
    assert 'image("dot.png"' in _image_paths("![](dot.png)\n")
