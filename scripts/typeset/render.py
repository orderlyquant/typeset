"""Render a Markdown/Quarto file to PDF through Quarto or Pandoc + Typst."""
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
from .stage import _FRONT, Staging, read_front_matter, resolve_fonts, stage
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
    """An engine failed; `message` says what failed and `log` holds the engine's output.

    str() is the message plus the last LOG_TAIL lines of the log, so a traceback (CI, an agent)
    shows why the engine failed; the CLI prints `message` and then the whole log instead.
    """

    LOG_TAIL = 40

    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.message = message
        self.log = log

    def __str__(self) -> str:
        lines = self.log.splitlines()
        if not lines:
            return self.message
        tail = lines[-self.LOG_TAIL:]
        if len(lines) > len(tail):
            tail.insert(0, f"[... {len(lines) - len(tail)} earlier lines of the log omitted]")
        return "\n".join([self.message, *tail])


@dataclass
class RenderResult:
    pdf: Path
    engine: str
    warnings: List[str] = field(default_factory=list)
    typ: Optional[Path] = None  # the kept .typ, when keep_typ was set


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

    def pandoc(out: Path, extra_args: List[str]) -> None:
        filters = [a for f in PRE_AST_FILTERS + FILTERS for a in ("--lua-filter", str(f))]
        _run(engines.pandoc + [str(src), "-t", "typst", "--template", str(tpl),
                               "--metadata-file", str(s.meta_file), *filters, *extra_args, "-o", str(out)],
             "Pandoc")

    # The .typ is compiled from the staging folder with --root at the filesystem anchor,
    # so the image filter turns relative image paths into root-relative ones.
    root = Path(src.anchor)
    doc_dir = "/" + src.parent.relative_to(root).as_posix()
    # Passed as metadata, not an environment variable, so non-ASCII folders survive on Windows.
    pandoc(typ, ["-M", f"typeset-doc-dir={doc_dir}", "--lua-filter", str(IMAGE_PATHS_FILTER)])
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


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def check_page_breaks(text: str) -> Optional[int]:
    """Return the 1-based line of a `---` that Pandoc would read as a YAML block, else None.

    A `---` line after a blank line and directly followed by text starts a YAML metadata block
    (outside the opening front matter and code fences).
    """
    m = _FRONT.match(text.lstrip("\ufeff"))
    first = text.lstrip("\ufeff")[:m.end()].count("\n") if m else 0
    lines = text.lstrip("\ufeff").splitlines()
    fence = None
    for i in range(first, len(lines)):
        line = lines[i]
        f = _FENCE.match(line)
        if f:
            if fence is None:
                fence = f.group(1)
            elif f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence):
                fence = None
            continue
        if fence or line.rstrip() != "---":
            continue
        prev_blank = i == 0 or not lines[i - 1].strip()
        if prev_blank and i + 1 < len(lines) and lines[i + 1].strip():
            return i + 1
    return None


def _quarto_project(src: Path) -> Optional[Path]:
    for d in [src.parent, *src.parent.parents]:
        for name in ("_quarto.yml", "_quarto.yaml"):
            if (d / name).is_file():
                return d / name
    return None


def _project_config(cfg: Path) -> dict:
    try:
        data = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def _project_output_dir(cfg: Path) -> Optional[str]:
    """The project's output-dir, else Quarto's default for its type (_site / _book), else None."""
    project = _project_config(cfg).get("project")
    if not isinstance(project, dict):
        return None
    if project.get("output-dir"):
        return str(project["output-dir"])
    return {"website": "_site", "book": "_book"}.get(str(project.get("type")))


def locate_pdf(src: Path, engine: str) -> Path:
    """Find the PDF a render wrote: beside the source, or in an enclosing Quarto project's output dir."""
    pdf = src.with_suffix(".pdf")
    cfg = _quarto_project(src) if engine == "quarto" else None
    out = _project_output_dir(cfg) if cfg else None
    if cfg and out:
        cand = cfg.parent / out / src.parent.relative_to(cfg.parent) / pdf.name
        if cand.is_file():
            return cand
    if pdf.is_file():
        return pdf
    if cfg:
        where = f"whose output dir is '{out}'" if out else "which sets no output-dir"
        raise RenderError(f"{engine} finished but {pdf.name} was not found. The document is inside a Quarto "
                          f"project ({cfg}) {where}; check that project's settings.")
    raise RenderError(f"{engine} finished but {pdf.name} was not written")


def _template_options(meta: dict) -> dict:
    """Front-matter `template-options` (with `options` as an alias; template-options wins)."""
    merged: dict = {}
    for key in ("options", "template-options"):
        if isinstance(meta.get(key), dict):
            merged.update(meta[key])
    return merged


def render(src: Path, template: Optional[str] = None, engine: Optional[str] = None,
           keep_typ: bool = False) -> RenderResult:
    """Render src to a PDF beside it; raises RenderError if an engine fails.

    A `<stem>.typ` that already exists beside the source is moved aside for the render and restored
    afterwards; with keep_typ the kept output is then written to `<stem>.typeset.typ`.
    """
    src = Path(src).resolve()
    line = check_page_breaks(src.read_text(encoding="utf-8", errors="replace"))
    if line is not None:
        raise RenderError(
            f"line {line}: '---' is followed directly by text, so Pandoc/Quarto read it as the start of a YAML "
            "block. Put a blank line after '---' (that is how you write a page break).")
    meta = read_front_matter(src)
    t = get_template(str(template or meta.get("template") or default_template_for(src.suffix)))
    try:
        fonts = resolve_fonts(meta, t)
    except ValueError as exc:
        raise RenderError(str(exc)) from None
    options = {**t.options, **_template_options(meta)}
    engines = find_engines()
    chosen = choose_engine(src, engines, engine)

    typ = src.with_suffix(".typ")
    bak = typ.with_name(typ.name + ".typeset-bak")
    kept = src.with_name(src.stem + ".typeset.typ")
    moved = False
    if typ.exists():
        if bak.exists():
            raise RenderError(f"{bak.name} already exists beside the source (left by an interrupted render?). "
                              f"It may hold your original {typ.name}; move it back or delete it, then retry.")
        typ.replace(bak)
        moved = True
    kept_path: Optional[Path] = None

    # Only remove what this render creates; leave anything the user already had.
    leftovers = [src.parent / f"{src.stem}_files", src.parent / ".quarto"]
    if not keep_typ:
        leftovers.append(typ)
    leftovers = [p for p in leftovers if not p.exists()]
    try:
        with stage(src, t, fonts, options) as s:
            if chosen == "quarto":
                _render_quarto(src, s, engines, keep_typ)
            else:
                _render_pandoc(src, s, engines, keep_typ)
        if keep_typ:
            kept_path = kept if moved else typ
            if moved and typ.exists():
                typ.replace(kept)
        pdf = locate_pdf(src, chosen)
    finally:
        for p in leftovers:
            _remove(p)
        if moved:
            _remove(typ)  # whatever this render left under the user's file name
            bak.replace(typ)

    warnings = [f"Font not in your preference list was used: {n}"
                for n in sorted(unlisted_fonts(embedded_fonts(pdf), fonts))]
    return RenderResult(pdf, chosen, warnings, kept_path)
