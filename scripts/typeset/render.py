"""Render a Markdown/Quarto file to PDF through Quarto or Pandoc + Typst."""
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

from .config import REPO_ROOT
from .engines import Engines, choose_engine, find_engines
from .pdffonts import embedded_fonts, unlisted_fonts
from .stage import Staging, read_front_matter, resolve_fonts, stage
from .templates import default_template_for, get_template

FONT_DIR = REPO_ROOT / "fonts"
WRAPPERS = REPO_ROOT / "wrappers"
# Wikilinks first so links inside attributed quotes are rewritten before the quote is rendered.
FILTERS = [WRAPPERS / "filters" / f for f in ("wikilinks.lua", "quote-attribution.lua", "landscape.lua")]
# Run before Quarto parses its floats; later, Quarto would already have dropped the caption.
PRE_AST_FILTERS = [WRAPPERS / "filters" / "table-captions.lua"]
IMAGE_PATHS_FILTER = WRAPPERS / "pandoc-image-paths.lua"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class RenderError(RuntimeError):
    """An engine failed; `log` holds its output."""

    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.log = log


@dataclass
class RenderResult:
    pdf: Path
    engine: str
    warnings: List[str] = field(default_factory=list)


def _run(argv: List[str], what: str, **kwargs) -> None:
    proc = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)
    if proc.returncode != 0:
        log = _ANSI.sub("", (proc.stderr or "") + (proc.stdout or ""))
        raise RenderError(f"{what} failed (exit {proc.returncode})", log.strip())


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    elif path.exists():
        path.unlink()


def _render_quarto(src: Path, s: Staging, engines: Engines, keep_typ: bool) -> None:
    meta = yaml.safe_load(s.meta_file.read_text(encoding="utf-8")) or {}
    meta.update({
        "template-partials": [s.rel_from_doc(s.template_partial), s.rel_from_doc(s.show_partial)],
        "filters": [{"path": s.rel_from_doc(f), "at": "pre-ast"} for f in PRE_AST_FILTERS]
                   + [s.rel_from_doc(f) for f in FILTERS],
        "font-paths": [s.rel_from_doc(FONT_DIR)],
        "keep-typ": keep_typ,
        # Quarto reads a front matter `template:` (our template name) as a Pandoc template path.
        "template": None,
    })
    s.meta_file.write_text(yaml.safe_dump(meta, allow_unicode=True), encoding="utf-8")
    _run([engines.quarto, "render", src.name, "--to", "typst", "--metadata-file", s.rel_from_doc(s.meta_file)],
         "Quarto render", cwd=src.parent)


def _render_pandoc(src: Path, s: Staging, engines: Engines, keep_typ: bool) -> None:
    tpl = s.dir / "template.typst"
    tpl.write_text(
        s.template_partial.read_text(encoding="utf-8") + "\n"
        + s.show_partial.read_text(encoding="utf-8") + "\n$body$\n",
        encoding="utf-8",
    )
    typ = s.dir / f"{src.stem}.typ"

    def pandoc(out: Path, extra_filters: List[Path], env: Optional[dict] = None) -> None:
        filters = [a for f in PRE_AST_FILTERS + FILTERS + extra_filters for a in ("--lua-filter", str(f))]
        _run(engines.pandoc + [str(src), "-t", "typst", "--template", str(tpl),
                               "--metadata-file", str(s.meta_file), *filters, "-o", str(out)],
             "Pandoc", env=env)

    # The .typ is compiled from the staging folder with --root at the filesystem anchor,
    # so the image filter turns relative image paths into root-relative ones.
    root = Path(src.anchor)
    doc_dir = "/" + src.parent.relative_to(root).as_posix()
    pandoc(typ, [IMAGE_PATHS_FILTER], {**os.environ, "TYPESET_DOC_DIR": doc_dir})
    pdf = src.with_suffix(".pdf")
    if engines.typst_cli:
        _run([engines.typst_cli, "compile", "--root", str(root), "--font-path", str(FONT_DIR), str(typ), str(pdf)],
             "Typst compile")
    else:
        import typst

        try:
            typst.compile(str(typ), output=str(pdf), root=str(root), font_paths=[str(FONT_DIR)])
        except Exception as exc:  # the typst module raises its own error types
            raise RenderError("Typst compile failed", str(exc)) from exc
    if keep_typ:
        # The kept copy sits beside the source, so its image paths stay relative (as Quarto's do).
        pandoc(src.with_suffix(".typ"), [])


def render(src: Path, template: Optional[str] = None, engine: Optional[str] = None,
           keep_typ: bool = False) -> RenderResult:
    """Render src to a PDF beside it; raises RenderError if an engine fails."""
    src = Path(src).resolve()
    meta = read_front_matter(src)
    t = get_template(str(template or meta.get("template") or default_template_for(src.suffix)))
    fonts = resolve_fonts(meta, t)
    doc_options = meta.get("options")
    options = {**t.options, **(doc_options if isinstance(doc_options, dict) else {})}
    engines = find_engines()
    chosen = choose_engine(src, engines, engine)

    # Only remove what this render creates; leave anything the user already had.
    leftovers = [src.parent / f"{src.stem}_files", src.parent / ".quarto"]
    if not keep_typ:
        leftovers.append(src.with_suffix(".typ"))
    leftovers = [p for p in leftovers if not p.exists()]
    try:
        with stage(src, t, fonts, options) as s:
            if chosen == "quarto":
                _render_quarto(src, s, engines, keep_typ)
            else:
                _render_pandoc(src, s, engines, keep_typ)
    finally:
        for p in leftovers:
            _remove(p)

    pdf = src.with_suffix(".pdf")
    if not pdf.is_file():
        raise RenderError(f"{chosen} finished but {pdf.name} was not written")
    warnings = [f"Font not in your preference list was used: {n}"
                for n in sorted(unlisted_fonts(embedded_fonts(pdf), fonts))]
    return RenderResult(pdf, chosen, warnings)
