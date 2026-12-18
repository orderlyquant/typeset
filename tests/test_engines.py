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


def _no_path(monkeypatch):
    from typeset import engines
    monkeypatch.setattr(engines.shutil, "which", lambda n: None)
    monkeypatch.delenv("QUARTO_PATH", raising=False)
    return engines


def test_quarto_path_env_var_is_used(monkeypatch, tmp_path):
    engines = _no_path(monkeypatch)
    fake = tmp_path / "quarto"
    fake.write_text("")
    monkeypatch.setenv("QUARTO_PATH", str(fake))
    monkeypatch.setattr(engines, "_known_quarto_locations", lambda: [])
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.8.26")
    assert engines.find_engines().quarto == str(fake)


def test_quarto_found_in_a_known_install_location(monkeypatch, tmp_path):
    engines = _no_path(monkeypatch)
    fake = tmp_path / "Positron" / "quarto" / "bin" / "quarto"
    fake.parent.mkdir(parents=True)
    fake.write_text("")
    monkeypatch.setattr(engines, "_known_quarto_locations", lambda: [tmp_path / "missing", fake])
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.11.9")
    assert engines.find_engines().quarto == str(fake)


def test_path_quarto_wins_over_known_locations(monkeypatch, tmp_path):
    engines = _no_path(monkeypatch)
    fake = tmp_path / "quarto"
    fake.write_text("")
    monkeypatch.setattr(engines.shutil, "which", lambda n: "/on/path/quarto" if n == "quarto" else None)
    monkeypatch.setattr(engines, "_known_quarto_locations", lambda: [fake])
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.8.26")
    assert engines.find_engines().quarto == "/on/path/quarto"


def test_old_path_quarto_falls_through_to_a_newer_bundled_one(monkeypatch, tmp_path):
    engines = _no_path(monkeypatch)
    fake = tmp_path / "quarto"
    fake.write_text("")
    monkeypatch.setattr(engines.shutil, "which", lambda n: "/on/path/quarto" if n == "quarto" else None)
    monkeypatch.setattr(engines, "_known_quarto_locations", lambda: [fake])
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.5.57" if p == "/on/path/quarto" else "1.11.9")
    e = engines.find_engines()
    assert e.quarto == str(fake) and e.quarto_old is None


def test_only_old_quarto_anywhere_is_reported(monkeypatch, tmp_path):
    engines = _no_path(monkeypatch)
    fake = tmp_path / "quarto"
    fake.write_text("")
    monkeypatch.setattr(engines, "_known_quarto_locations", lambda: [fake])
    monkeypatch.setattr(engines, "_quarto_version", lambda p: "1.4.0")
    e = engines.find_engines()
    assert e.quarto is None and e.quarto_old == "1.4.0"


def test_known_locations_cover_positron_on_every_os(monkeypatch):
    from typeset import engines
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\b\AppData\Local")
    monkeypatch.setenv("ProgramFiles", r"C:\Program Files")
    text = " ".join(str(p).replace("\\", "/") for p in engines._known_quarto_locations())
    assert "Positron" in text and "quarto" in text.lower()
