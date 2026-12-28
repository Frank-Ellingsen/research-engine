"""Arbeid som tar lang tid, utenfor Streamlit sin egen kjøring. Ellers stopper det når brukeren bytter side."""
from __future__ import annotations

import logging
import subprocess
import sys
import threading
import tomllib

from . import motor
from .__main__ import ROT, velg_leverandor
from .kunnskap import Kunnskap
from .lager import Lager
from .tjenester import Tjenestefeil

log = logging.getLogger("research")


def konfig() -> dict:
    return tomllib.loads((ROT / "config.toml").read_text(encoding="utf-8"))


def kunnskap(k: dict) -> Kunnskap:
    return Kunnskap(ROT / "data" / "kunnskap.db", ROT / k["kunnskap"]["mappe"], k)


def lager() -> Lager:
    return Lager(ROT / "data" / "research.db")


def loggfil():
    return ROT / "data" / "oppdater.log"


def start_oppdatering() -> None:
    """Egen prosess, så den fortsetter når appen lukkes. Låsen i Kunnskap hindrer to samtidig."""
    loggfil().parent.mkdir(parents=True, exist_ok=True)
    with loggfil().open("w", encoding="utf-8") as ut:
        subprocess.Popen([sys.executable, "-m", "research", "--oppdater"], cwd=ROT, stdout=ut, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Rapportjobb(logging.Handler):
    """Lager én rapport om gangen i en egen tråd, og tar vare på loggen til visning."""

    def __init__(self):
        super().__init__(logging.INFO)
        self.traad: threading.Thread | None = None
        self.linjer: list[str] = []
        self.tema, self.feil, self.fil = "", None, None

    def emit(self, post: logging.LogRecord) -> None:
        if post.thread == (self.traad and self.traad.ident):
            self.linjer.append(post.getMessage())

    @property
    def kjorer(self) -> bool:
        return bool(self.traad and self.traad.is_alive())

    def start(self, k: dict, tema: str) -> None:
        if self.kjorer:
            return
        self.tema, self.feil, self.fil, self.linjer = tema, None, None, []
        self.traad = threading.Thread(target=self._kjor, args=(k, tema), daemon=True)
        self.traad.start()

    def _kjor(self, k: dict, tema: str) -> None:
        log.setLevel(logging.INFO)
        log.addHandler(self)
        try:
            self.fil, _ = motor.kjor(k, lager(), tema, velg_leverandor(k["sok"]["leverandor"]), ROT / "rapporter")
        except (motor.Stopp, Tjenestefeil) as e:
            self.feil = str(e)
        except Exception as e:  # ellers forsvinner feilen i tråden
            log.exception("Uventet feil")
            self.feil = f"Uventet feil: {type(e).__name__}: {e}"
        finally:
            log.removeHandler(self)
