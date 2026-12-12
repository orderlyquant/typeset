"""List available templates: python scripts/templates.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from typeset.console import configure_streams  # noqa: E402
from typeset.templates import discover_templates  # noqa: E402


def main() -> int:
    configure_streams()
    for t in discover_templates().values():
        print(f"{t.name}  {t.family}  {t.description}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
