"""Keep a successful command from failing on a character the console can't encode.

On Windows, redirected or piped stdout encodes with the ANSI code page (cp1252)
and errors="strict". One unencodable character, from PokeAPI data or a stray
glyph, raises UnicodeEncodeError and the command exits 1 after its work is done.
Linux and macOS default to UTF-8, so there this is a no-op in practice.

Only the error handler changes. The encoding stays as it is, so
``display.common.get_chars`` still sees cp1252 and picks its ASCII fallbacks.
JSON output is unaffected because ``json.dumps`` escapes non-ASCII by default.
"""

import io
import sys


def make_output_safe() -> None:
    """Replace unencodable characters on stdout and stderr instead of raising."""
    for stream in (sys.stdout, sys.stderr):
        # None under pythonw; test runners may swap in a StringIO. stderr is
        # already "backslashreplace" by default, which never raises, so only
        # strict streams change.
        if isinstance(stream, io.TextIOWrapper) and stream.errors == "strict":
            stream.reconfigure(errors="replace")
