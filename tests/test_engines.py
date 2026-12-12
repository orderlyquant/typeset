from pathlib import Path

import pytest

from typeset.engines import EngineError, Engines, choose_engine, find_engines


def test_qmd_requires_quarto():
    with pytest.raises(EngineError, match="needs Quarto 1.8"):
        choose_engine(Path("a.qmd"), Engines(None, ["pandoc"], "typst", False))


def test_prefers_quarto():
    assert choose_engine(Path("a.md"), Engines("quarto", ["pandoc"], "typst", False)) == "quarto"


def test_falls_back_to_pandoc():
    assert choose_engine(Path("a.md"), Engines(None, ["pandoc"], None, True)) == "pandoc"


def test_nothing_available():
    with pytest.raises(EngineError, match="pip install --user typst pypandoc_binary"):
        choose_engine(Path("a.md"), Engines(None, None, None, False))


def test_force_pandoc_and_unavailable_force():
    e = Engines("quarto", ["pandoc"], None, False)
    assert choose_engine(Path("a.md"), e, force="pandoc") == "pandoc"
    with pytest.raises(EngineError):
        choose_engine(Path("a.md"), Engines(None, ["pandoc"], None, False), force="quarto")


def test_find_engines_returns_engines():
    assert isinstance(find_engines(), Engines)
