import pytest

from typeset.config import ROLES, load_fonts_config, load_settings, merge_fonts


def test_default_body_chain():
    assert load_fonts_config()["body"] == ["Concourse T3", "Source Serif 4", "Libertinus Serif"]


def test_all_roles_present():
    assert set(load_fonts_config()) == set(ROLES)


def test_override_prepends_and_dedupes():
    base = {"body": ["Concourse T3", "Source Serif 4", "Libertinus Serif"]}
    out = merge_fonts(base, {"body": ["EB Garamond", "Source Serif 4"]})
    assert out["body"] == ["EB Garamond", "Source Serif 4", "Concourse T3", "Libertinus Serif"]


def test_later_override_wins_front():
    out = merge_fonts({"body": ["A"]}, {"body": ["B"]}, {"body": ["C"]})
    assert out["body"] == ["C", "B", "A"]


def test_unknown_role_rejected():
    with pytest.raises(ValueError, match="sidebar"):
        merge_fonts({"body": ["A"]}, {"sidebar": ["X"]})


def test_author_setting():
    assert load_settings()["author"] == "Brandon Farr"


def test_string_role_becomes_one_element_list():
    assert merge_fonts({"body": ["A"]}, {"body": "B"})["body"] == ["B", "A"]


def test_none_override_is_no_override():
    assert merge_fonts({"body": ["A"]}, None, {})["body"] == ["A"]
    assert merge_fonts({"body": ["A"]}, {"body": None})["body"] == ["A"]


@pytest.mark.parametrize("bad", ["EB Garamond", ["EB Garamond"], 3])
def test_non_mapping_fonts_rejected(bad):
    with pytest.raises(ValueError, match=r"fonts: \{body: \"Font Name\"\}"):
        merge_fonts({"body": ["A"]}, bad)


def test_template_yml_string_chain_is_normalised(tmp_path):
    from typeset.templates import discover_templates
    d = tmp_path / "t"
    d.mkdir()
    (d / "template.yml").write_text("name: t\nfonts: {body: Some Font}\n", encoding="utf-8")
    assert discover_templates(tmp_path)["t"].fonts == {"body": ["Some Font"]}
