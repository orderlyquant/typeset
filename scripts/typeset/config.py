"""Load font chains and settings, and merge per-document font overrides."""
from pathlib import Path
from typing import Dict, List, Optional

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ROLES = ("body", "quote", "heading", "table", "code", "math")

FONTS_PATH = REPO_ROOT / "config" / "fonts.yml"
SETTINGS_PATH = REPO_ROOT / "config" / "settings.yml"


def _load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_fonts_config(path: Optional[Path] = None) -> Dict[str, List[str]]:
    """Return the role -> font chain mapping from fonts.yml."""
    data = _load_yaml(Path(path) if path else FONTS_PATH)
    return {role: [str(f) for f in fonts] for role, fonts in data.items()}


def load_settings(path: Optional[Path] = None) -> dict:
    """Return settings.yml as a dict."""
    return _load_yaml(Path(path) if path else SETTINGS_PATH)


def merge_fonts(
    base: Dict[str, List[str]], *overrides: Dict[str, List[str]]
) -> Dict[str, List[str]]:
    """Prepend each override's fonts to the role's chain, dropping duplicates.

    Later overrides go in front of earlier ones. Unknown roles raise ValueError.
    """
    merged = {role: list(fonts) for role, fonts in base.items()}
    for override in overrides:
        for role, fonts in override.items():
            if role not in ROLES:
                raise ValueError(
                    f"Unknown font role '{role}'. Valid roles: {', '.join(ROLES)}"
                )
            merged[role] = list(fonts) + merged.get(role, [])
    for role, fonts in merged.items():
        seen = set()
        merged[role] = [f for f in fonts if not (f in seen or seen.add(f))]
    return merged
