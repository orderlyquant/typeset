"""Start a new document: python scripts/new.py TITLE [options]. Prints the new file's path."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from typeset.console import configure_streams  # noqa: E402
from typeset.newdoc import new_document  # noqa: E402
from typeset.templates import UnknownTemplateError  # noqa: E402


def main(argv=None) -> int:
    configure_streams()
    parser = argparse.ArgumentParser(description="Create a starter Markdown/Quarto document.")
    parser.add_argument("title")
    parser.add_argument("--kind", choices=["md", "qmd"], default="md")
    parser.add_argument("--template", help="template name (default: by file type)")
    parser.add_argument("--lang", choices=["r", "python"], default="r", help="chunk language for qmd")
    parser.add_argument("--dir", type=Path, default=Path("."), help="output directory")
    args = parser.parse_args(argv)
    try:
        path = new_document(args.title, args.kind, args.template, args.lang, args.dir)
    except (FileExistsError, UnknownTemplateError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
