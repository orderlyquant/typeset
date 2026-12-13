"""Make stdout/stderr safe for any text, whatever the console code page."""
import sys


def configure_streams() -> None:
    """Never crash on an unencodable character.

    Piped output (an agent reading it) becomes UTF-8; an interactive console keeps its encoding but
    escapes what it cannot show.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            if stream.isatty():
                reconfigure(errors="backslashreplace")
            else:
                reconfigure(encoding="utf-8", errors="backslashreplace")
        except (OSError, ValueError):
            pass
