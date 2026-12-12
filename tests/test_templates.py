import pytest

from typeset.templates import (
    UnknownTemplateError,
    bundle_template,
    default_template_for,
    discover_templates,
    fonts_to_typst,
    get_template,
)


def test_discovers_three_templates():
    assert list(discover_templates()) == ["concourse", "equity", "report"]


def test_families():
    t = discover_templates()
    assert (t["concourse"].family, t["equity"].family, t["report"].family) == ("writing", "writing", "report")


def test_descriptions():
    t = discover_templates()
    assert t["concourse"].description == "Concourse T3 writing — notes, letters, long-form reading"
    assert t["equity"].description == "Concourse body with quotes in Equity Text B"
    assert t["report"].description == "Data reports from R/Python — figures, tables, code"


def test_equity_quote_override():
    assert get_template("equity").fonts["quote"][0] == "Equity Text B"


def test_overrides_are_partial():
    assert get_template("equity").fonts == {"quote": ["Equity Text B", "Source Serif 4", "Libertinus Serif"]}
    assert get_template("concourse").fonts == {}
    assert get_template("concourse").options == {}


def test_template_dir_points_at_folder():
    t = get_template("report")
    assert (t.dir / "template.typ").is_file()


def test_unknown_template_lists_available():
    with pytest.raises(UnknownTemplateError, match="Available: concourse, equity, report"):
        get_template("fancy")


def test_unknown_template_message_and_fields():
    with pytest.raises(UnknownTemplateError) as exc:
        get_template("fancy")
    assert str(exc.value) == "Unknown template 'fancy'. Available: concourse, equity, report"
    assert exc.value.name == "fancy"
    assert exc.value.available == ["concourse", "equity", "report"]


def test_underscore_dirs_ignored(tmp_path):
    (tmp_path / "_core").mkdir(); (tmp_path / "_core" / "template.yml").write_text("name: core")
    assert discover_templates(tmp_path) == {}


def test_dirs_without_yml_ignored(tmp_path):
    (tmp_path / "draft").mkdir()
    (tmp_path / "zeta").mkdir(); (tmp_path / "zeta" / "template.yml").write_text("family: writing\n")
    (tmp_path / "alpha").mkdir(); (tmp_path / "alpha" / "template.yml").write_text("family: report\n")
    found = discover_templates(tmp_path)
    assert list(found) == ["alpha", "zeta"]
    assert found["alpha"].fonts == {} and found["alpha"].options == {}


def test_bundle_strips_core_import():
    text = bundle_template(get_template("concourse"))
    assert '#import "../_core/base.typ"' not in text
    assert text.index("#let typeset-base") < text.index("#let typeset-doc")


def test_bundle_defines_helpers():
    text = bundle_template(get_template("report"))
    assert "#let horizontalrule = pagebreak()" in text
    assert "#let landscape(body) = page(flipped: true, body)" in text


def test_defaults_by_suffix():
    assert default_template_for(".md") == "concourse" and default_template_for(".qmd") == "report"


def test_default_for_unknown_suffix():
    with pytest.raises(ValueError, match=".txt"):
        default_template_for(".txt")


def test_fonts_to_typst_keeps_single_item_arrays():
    out = fonts_to_typst({"body": ["A", "B"], "code": ["Mono"]})
    assert out == '(body: ("A","B",), code: ("Mono",))'


def test_fonts_to_typst_escapes_quotes():
    assert fonts_to_typst({"body": ['Odd "Name"\\']}) == '(body: ("Odd \\"Name\\"\\\\",))'


def test_fonts_to_typst_empty():
    assert fonts_to_typst({}) == "(:)"
