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


def build_zip(out: Path) -> Path:
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    files = [ROOT / f for f in INCLUDE_FILES if (ROOT / f).is_file()]
    for d in INCLUDE_DIRS:
        files += sorted(p for p in (ROOT / d).rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            rel = p.relative_to(ROOT)
            if _wanted(rel):
                zf.write(p, "typeset/" + rel.as_posix())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "dist" / "typeset.zip"))
    args = ap.parse_args(argv)
    print(build_zip(Path(args.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
