"""Render a Markdown or Quarto file to PDF: python scripts/render.py FILE [options]."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from typeset.console import configure_streams  # noqa: E402
from typeset.engines import EngineError  # noqa: E402
from typeset.render import RenderError, render  # noqa: E402
from typeset.templates import UnknownTemplateError  # noqa: E402


def main(argv=None) -> int:
    configure_streams()
    parser = argparse.ArgumentParser(description="Render Markdown/Quarto to PDF via Typst.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--template", help="template name (default: front matter, then by file type)")
    parser.add_argument("--engine", choices=["quarto", "pandoc"], help="force a rendering engine")
    parser.add_argument("--keep-typ", action="store_true", help="keep the intermediate .typ beside the source")
    args = parser.parse_args(argv)
    if not args.file.is_file():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        return 1
    try:
        result = render(args.file, template=args.template, engine=args.engine, keep_typ=args.keep_typ)
    except RenderError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        if exc.log:
            print(exc.log, file=sys.stderr)
        return 1
    except (EngineError, UnknownTemplateError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(result.pdf)
    if result.typ:
        print(f"Kept: {result.typ}")
    for warning in result.warnings:
        print(f"Warning: {warning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
