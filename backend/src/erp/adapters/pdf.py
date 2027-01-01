"""Makes PDF files from HTML. The only file that uses WeasyPrint (research R5)."""

from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from html import escape
from threading import Lock
from typing import Any

import weasyprint
from weasyprint.urls import URLFetcher

TYPE = "application/pdf"
# Files are made in processes of their own. Inside the web process each one would wait for the
# pages of other people again and again, and take 10 seconds on a busy day instead of a part of one.
AT_ONCE = 2
_pool: ProcessPoolExecutor | None = None
_lock = Lock()

_STYLE = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: 'Noto Sans', 'Noto Sans Devanagari', 'Noto Sans Tamil', 'Noto Sans Telugu',
  'Noto Sans Kannada', 'Noto Sans Malayalam', 'Noto Sans Bengali', 'Noto Sans Gujarati',
  'Noto Sans Gurmukhi', 'Noto Sans Oriya', 'Noto Nastaliq Urdu', 'Noto Sans Arabic', sans-serif;
  font-size: 10pt; line-height: 1.45; color: #1c1b22; }
h1 { font-size: 16pt; margin: 0; }
h2 { font-size: 11pt; margin: 6mm 0 2mm; }
p { margin: 0 0 1.5mm; }
.head { border-bottom: 1.5pt solid #1c1b22; padding-bottom: 3mm; margin-bottom: 5mm; }
.warn { border: 1pt solid #8c1d18; color: #8c1d18; padding: 2mm 3mm; font-weight: 700; }
.small { font-size: 8.5pt; color: #55535f; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0 5mm; }
th, td { border-bottom: 0.5pt solid #b9b6c3; padding: 1.6mm 2mm; text-align: start;
  vertical-align: top; }
thead th { border-bottom: 1pt solid #1c1b22; }
.end { text-align: end; }
table.facts { width: auto; }
table.facts th { font-weight: 400; color: #55535f; padding-inline-start: 0; }
table.facts th, table.facts td { border: 0; padding-block: 0.6mm; }
tr { break-inside: avoid; }
"""


class _NoAddress(URLFetcher):  # type: ignore[misc]
    """Files are made only from the text given. Nothing is read from a disk or a network."""

    def fetch(self, url: str, headers: Any = None) -> Any:
        raise ValueError("no addresses in files")


_nothing = _NoAddress()  # made once, because it reads the certificates of the system


def text(value: Any) -> str:
    """Anything that people entered must go through this."""
    return escape(str(value))


def _write(page: str) -> bytes:
    made: bytes = weasyprint.HTML(string=page, url_fetcher=_nothing).write_pdf()
    return made


def _running(*, again: bool = False) -> ProcessPoolExecutor:
    global _pool
    with _lock:
        if _pool is None or again:
            _pool = ProcessPoolExecutor(AT_ONCE)
        return _pool


def make(title: str, body: str, language: str = "en") -> bytes:
    page = (
        f'<!doctype html><html lang="{text(language)}"><head><meta charset="utf-8">'
        f"<title>{text(title)}</title><style>{_STYLE}</style></head><body>{body}</body></html>"
    )
    try:
        return _running().submit(_write, page).result()
    except BrokenProcessPool:  # a process was ended, for example because memory ran out
        return _running(again=True).submit(_write, page).result()
