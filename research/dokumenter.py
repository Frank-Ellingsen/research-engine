"""Leser PDF, DOCX, Markdown og tekst, og deler teksten i biter."""
from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path

log = logging.getLogger("research")
TYPER = (".pdf", ".docx", ".md", ".txt")
logging.getLogger("pypdf").setLevel(logging.ERROR)  # advarer om små formatfeil på nesten hver side


class Lesefeil(Exception):
    """Filen kan ikke leses. Meldingen vises til brukeren."""


def finn(mappe: Path) -> list[Path]:
    return sorted(f for f in mappe.rglob("*") if f.suffix.lower() in TYPER and f.is_file() and not f.name.startswith("~$"))


def _rens(tekst: str) -> str:
    """PDF-er kan gi nulltegn og halve tegnpar, som SQLite og JSON ikke tar imot."""
    return tekst.replace("\0", "").encode("utf-8", "replace").decode("utf-8").strip()


def les(fil: Path) -> Iterator[tuple[int | None, str]]:
    """Gir (side, tekst). Leser én side om gangen, så store filer ikke fyller minnet."""
    try:
        if fil.suffix.lower() == ".pdf":
            sider = _pdf(fil)
        elif fil.suffix.lower() == ".docx":
            sider = [(None, _docx(fil))]
        else:
            sider = [(None, fil.read_text(encoding="utf-8", errors="replace"))]
        for side, tekst in sider:
            if tekst := _rens(tekst):
                yield side, tekst
    except Exception as e:  # bibliotekene kaster mange ulike feil på ødelagte filer
        raise Lesefeil(f"{type(e).__name__}: {str(e)[:150]}") from e


def _pdf(fil: Path) -> Iterator[tuple[int, str]]:
    from pypdf import PdfReader
    with fil.open("rb") as f:
        for nr, side in enumerate(PdfReader(f).pages, 1):
            try:
                yield nr, side.extract_text() or ""
            except Exception as e:  # én ødelagt side skal ikke stoppe resten av filen
                log.warning("%s, side %d kan ikke leses: %s", fil.name, nr, type(e).__name__)


def _docx(fil: Path) -> str:
    import docx
    from docx.table import Table
    deler = []
    for x in docx.Document(str(fil)).iter_inner_content():
        if isinstance(x, Table):
            deler += [" | ".join(c.text.strip() for c in rad.cells) for rad in x.rows]
        else:
            deler.append(x.text)
    return "\n\n".join(d for d in deler if d.strip())


def del_opp(tekst: str, tegn: int) -> list[str]:
    """Samler hele avsnitt til biter på høyst så mange tegn. Lange avsnitt deles ved mellomrom, så ingen tekst går tapt."""
    biter, bit = [], ""
    for avsnitt in re.split(r"\n\s*\n", tekst):
        avsnitt = avsnitt.strip()
        if bit and len(bit) + len(avsnitt) + 2 > tegn:
            biter.append(bit)
            bit = ""
        while len(avsnitt) > tegn:
            kutt = max(avsnitt.rfind(" ", 0, tegn + 1), avsnitt.rfind("\n", 0, tegn + 1))
            kutt = kutt if kutt > 0 else tegn
            biter.append(avsnitt[:kutt].strip())
            avsnitt = avsnitt[kutt:].strip()
        if avsnitt:
            bit = f"{bit}\n\n{avsnitt}" if bit else avsnitt
    return biter + [bit] if bit else biter
