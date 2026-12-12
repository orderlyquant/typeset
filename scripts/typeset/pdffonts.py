"""List fonts embedded in a PDF and flag those outside the configured font chains."""
import re
from pathlib import Path
from typing import Dict, List, Set

_BASEFONT = re.compile(rb"/BaseFont\s*/([^\s/<>\[\]()%{}]+)")
_SUBSET = re.compile(r"^[A-Z]{6}\+")
_HEX = re.compile(r"#([0-9A-Fa-f]{2})")
_ALIASES = {"newcomputermodernmath": "newcmmath"}


def embedded_fonts(pdf: Path) -> Set[str]:
    """Return /BaseFont names, without the subset prefix or -Identity-H suffix."""
    names = set()
    for raw in _BASEFONT.findall(Path(pdf).read_bytes()):
        name = _HEX.sub(lambda m: chr(int(m.group(1), 16)), raw.decode("latin-1"))
        name = _SUBSET.sub("", name)
        if name.endswith("-Identity-H"):
            name = name[: -len("-Identity-H")]
        names.add(name)
    return names


def _norm(name: str) -> str:
    return re.sub(r"[\s-]", "", name).lower()


def unlisted_fonts(embedded: Set[str], fonts: Dict[str, List[str]]) -> Set[str]:
    """Embedded names that do not start with any chain family (normalized)."""
    families = {_norm(f) for chain in fonts.values() for f in chain}
    families |= {_ALIASES[f] for f in families if f in _ALIASES}
    return {e for e in embedded if not any(_norm(e).startswith(f) for f in families)}
