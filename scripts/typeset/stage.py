"""Stage template partials and metadata in a temp folder for one render."""
import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterator, List

import yaml

from .config import REPO_ROOT, load_fonts_config, merge_fonts
from .templates import Template, _typst_string, bundle_template, fonts_to_typst

SHOW_WRAPPER = REPO_ROOT / "wrappers" / "typst-show.typ"
_FRONT = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", re.DOTALL)


def _relpath(path, start) -> str:
    """os.path.relpath; raises ValueError when path and start are on different Windows drives."""
    return os.path.relpath(path, start)


def options_to_typst(options: dict) -> str:
    """Format options as a Typst dictionary of string values."""
    if not options:
        return "(:)"
    return "(" + ", ".join(f"{_typst_string(str(k))}: {_typst_string(str(v))}" for k, v in options.items()) + ")"


def _raw_typst(code: str) -> str:
    """Wrap code as a Pandoc raw typst inline so it passes through unescaped."""
    longest = max((len(m) for m in re.findall(r"`+", code)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence}{code}{fence}{{=typst}}"


@dataclass
class Staging:
    dir: Path
    template_partial: Path
    show_partial: Path
    meta_file: Path
    rel_from_doc: Callable[[Path], str]


def read_front_matter(path: Path) -> dict:
    """Parse the leading YAML block; {} if absent or unparsable."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        m = _FRONT.match(text)
        data = yaml.safe_load(m.group(1)) if m else None
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def resolve_fonts(src_meta: dict, template: Template) -> Dict[str, List[str]]:
    return merge_fonts(load_fonts_config(), template.fonts, src_meta.get("fonts", {}))


@contextmanager
def stage(src: Path, template: Template, fonts: Dict[str, List[str]], options: dict) -> Iterator[Staging]:
    src = Path(src)
    doc_dir = src.parent
    tmp = Path(tempfile.mkdtemp())
    try:
        _relpath(tmp, doc_dir)
    except ValueError:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp = doc_dir / ".typeset-tmp"
        tmp.mkdir(exist_ok=True)
    try:
        template_partial = tmp / "typst-template.typ"
        show_partial = tmp / "typst-show.typ"
        meta_file = tmp / "meta.yml"
        template_partial.write_text(bundle_template(template), encoding="utf-8")
        shutil.copyfile(SHOW_WRAPPER, show_partial)
        meta = {
            "typeset-fonts-typst": _raw_typst(fonts_to_typst({k: list(v) for k, v in fonts.items() if v})),
            "typeset-options-typst": _raw_typst(options_to_typst(options or {})),
        }
        meta_file.write_text(yaml.safe_dump(meta, allow_unicode=True), encoding="utf-8")

        copies: Dict[Path, Path] = {}

        def rel_from_doc(p: Path) -> str:
            """p relative to the document folder, as Quarto requires for partials and filters.

            A path on another drive (the skill on C:, the note on a network drive or OneDrive) has no
            relative form, so it is copied into the staging folder, which can always be reached.
            """
            p = Path(p)
            try:
                return _relpath(p, doc_dir).replace("\\", "/")
            except ValueError:
                pass
            if p not in copies:
                dest = tmp / "res" / str(len(copies)) / p.name
                dest.parent.mkdir(parents=True, exist_ok=True)  # .typeset-tmp may survive a crash
                if p.is_dir():
                    shutil.copytree(p, dest, dirs_exist_ok=True)
                else:
                    shutil.copyfile(p, dest)
                copies[p] = dest
            return _relpath(copies[p], doc_dir).replace("\\", "/")

        yield Staging(tmp, template_partial, show_partial, meta_file, rel_from_doc)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
