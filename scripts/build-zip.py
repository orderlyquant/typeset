"""Build dist/typeset.zip for chat sandboxes that take an uploaded skill (stdlib only)."""
import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE_FILES = ["SKILL.md", "requirements.txt"]
INCLUDE_DIRS = ["config", "fonts", "templates", "wrappers", "starters", "scripts"]
SKIP_PARTS = {"__pycache__", ".git", ".DS_Store"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def _wanted(path: Path) -> bool:
    return not (SKIP_PARTS & set(path.parts)) and path.suffix not in SKIP_SUFFIXES


def _font_files(root: Path) -> list:
    """Files under fonts/ whose folder carries an OFL.txt; everything else is left out and reported."""
    files = []
    fonts = root / "fonts"
    if not fonts.is_dir():
        return files
    for child in sorted(fonts.iterdir()):
        if child.is_dir() and (child / "OFL.txt").is_file():
            files += sorted(p for p in child.rglob("*") if p.is_file())
        else:
            print(f"note: skipping fonts/{child.name} (no OFL.txt, so it may be a licensed font)", file=sys.stderr)
    return files


def build_zip(out: Path, root: Path = ROOT) -> Path:
    root = Path(root).resolve()
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    files = [root / f for f in INCLUDE_FILES if (root / f).is_file()]
    for d in INCLUDE_DIRS:
        if d == "fonts":
            files += _font_files(root)
        else:
            files += sorted(p for p in (root / d).rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            rel = p.relative_to(root)
            if _wanted(rel):
                zf.write(p, "typeset/" + rel.as_posix())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "dist" / "typeset.zip"))
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)  # for tests
    args = ap.parse_args(argv)
    print(build_zip(Path(args.out), Path(args.root)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
