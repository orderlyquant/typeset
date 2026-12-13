"""Create a new starter document from the files in starters/."""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from string import Template as StringTemplate
from typing import Optional

from typeset.config import REPO_ROOT, load_settings
from typeset.templates import default_template_for, get_template

STARTERS_DIR = REPO_ROOT / "starters"
LANGS = ("r", "python")


def slugify(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-") or "untitled"


def new_document(
    title: str,
    kind: str = "md",
    template: Optional[str] = None,
    lang: str = "r",
    directory: Path = Path("."),
    today: Optional[date] = None,
) -> Path:
    """Write `<date>_<slug>.<kind>` into directory and return its path; never overwrites."""
    if kind not in ("md", "qmd"):
        raise ValueError(f"Unknown kind '{kind}' (expected md or qmd)")
    if lang not in LANGS:
        raise ValueError(f"Unknown language '{lang}' (expected r or python)")
    today = today or date.today()
    template_name = get_template(template or default_template_for("." + kind)).name
    starter = "note.md" if kind == "md" else f"report-{lang}.qmd"
    body = StringTemplate((STARTERS_DIR / starter).read_text(encoding="utf-8")).substitute(
        title=json.dumps(title, ensure_ascii=False),
        author=json.dumps(load_settings().get("author", "")),
        date=today.isoformat(),
        template=template_name,
        heading=title,
    )
    path = Path(directory) / f"{today.isoformat()}_{slugify(title)}.{kind}"
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(body)
    return path
