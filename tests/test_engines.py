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
    e = Engines("quarto", ["pandoc"], None, True)
    assert choose_engine(Path("a.md"), e, force="pandoc") == "pandoc"
    with pytest.raises(EngineError):
        choose_engine(Path("a.md"), Engines(None, ["pandoc"], None, False), force="quarto")


def test_find_engines_returns_engines():
    assert isinstance(find_engines(), Engines)


def test_force_pandoc_needs_a_typst_backend():
    with pytest.raises(EngineError, match="typst"):
        choose_engine(Path("a.md"), Engines("quarto", ["pandoc"], None, False), force="pandoc")


def test_old_system_pandoc_is_skipped(monkeypatch):
    from typeset import engines
    monkeypatch.setattr(engines.shutil, "which", lambda n: "/fake/pandoc" if n == "pandoc" else None)
    monkeypatch.setattr(engines, "_pandoc_version", lambda exe: (2, 9))
    assert engines._find_pandoc(None) != ["/fake/pandoc"]
    monkeypatch.setattr(engines, "_pandoc_version", lambda exe: (3, 1))
    assert engines._find_pandoc(None) == ["/fake/pandoc"]


def test_old_quarto_is_reported(monkeypatch):
    from typeset import engines
    monkeypatch.setattr(engines.shutil, "which", lambda n: "/fake/quarto" if n == "quarto" else None)
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.5.57")
    e = engines.find_engines()
    assert e.quarto is None and e.quarto_old == "1.5.57"
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.8.26")
    e = engines.find_engines()
    assert e.quarto == "/fake/quarto" and e.quarto_old is None
