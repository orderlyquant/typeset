"""Discover templates, bundle them into self-contained Typst, and format font chains."""
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from typeset.config import REPO_ROOT, normalise_fonts

TEMPLATES_DIR = REPO_ROOT / "templates"
CORE_BASE = TEMPLATES_DIR / "_core" / "base.typ"
DEFAULT_TEMPLATES = {".md": "concourse", ".qmd": "report"}

_CORE_IMPORT = re.compile(r'^#import\s+"\.\./_core/base\.typ".*$', re.MULTILINE)


@dataclass(frozen=True)
class Template:
    name: str
    family: str
    description: str
    dir: Path
    fonts: Dict[str, List[str]]
    options: dict


class UnknownTemplateError(LookupError):
    def __init__(self, name: str, available: List[str]):
        self.name = name
        self.available = available
        super().__init__(f"Unknown template '{name}'. Available: {', '.join(available)}")


def _load_template(folder: Path) -> Template:
    with open(folder / "template.yml", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    try:
        fonts = normalise_fonts(data.get("fonts"))
    except ValueError as exc:
        raise ValueError(f"{folder / 'template.yml'}: {exc}") from None
    return Template(
        name=folder.name,
        family=str(data.get("family", "")),
        description=str(data.get("description", "")),
        dir=folder,
        fonts=fonts,
        options=dict(data.get("options") or {}),
    )


def discover_templates(root: Optional[Path] = None) -> Dict[str, Template]:
    """Return every `<root>/<name>/template.yml` (names not starting with `_`), sorted by name."""
    root = Path(root) if root else TEMPLATES_DIR
    folders = sorted(
        p for p in root.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "template.yml").is_file()
    )
    return {p.name: _load_template(p) for p in folders}


def get_template(name: str) -> Template:
    templates = discover_templates()
    if name not in templates:
        raise UnknownTemplateError(name, list(templates))
    return templates[name]


def default_template_for(suffix: str) -> str:
    try:
        return DEFAULT_TEMPLATES[suffix.lower()]
    except KeyError:
        raise ValueError(f"No default template for '{suffix}' files (expected .md or .qmd)") from None


def bundle_template(t: Template) -> str:
    """Return base.typ followed by the template's own Typst, with the relative base import removed."""
    base = CORE_BASE.read_text(encoding="utf-8")
    own = _CORE_IMPORT.sub("", (t.dir / "template.typ").read_text(encoding="utf-8"))
    return base.rstrip("\n") + "\n\n" + own


def _typst_string(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def fonts_to_typst(fonts: Dict[str, List[str]]) -> str:
    """Format role -> chain as a Typst dictionary; trailing commas keep 1-item arrays as arrays."""
    if not fonts:
        return "(:)"
    entries = [
        f"{role}: (" + "".join(_typst_string(f) + "," for f in chain) + ")"
        for role, chain in fonts.items()
    ]
    return "(" + ", ".join(entries) + ")"
