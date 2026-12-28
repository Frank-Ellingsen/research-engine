"""Kunnskapsbasen: indeks over filene i mappen, med vektorsøk og nøkkelordsøk i SQLite.

Teksten lagres først, så nøkkelordsøk virker med en gang. Vektorene fylles på etterpå, og en avbrutt kjøring fortsetter der den slapp."""
from __future__ import annotations

import hashlib
import logging
import re
import shutil
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import dokumenter, tjenester
from .motor import Stopp

log = logging.getLogger("research")
RAPPORTER = "research"  # undermappe for rapporter skrevet av en språkmodell
BUNKE = 8               # biter per kall til Ollama
STOPPORD = set("alle at av de den der det dette du eller en er et for fra har hva hvem hvilke hvilken hvor hvordan i ikke jeg kan man med men når og om på "
               "skal som så til ved vi var være the of and to in is what how".split())
SKJEMA = """
CREATE TABLE IF NOT EXISTS fil (id INTEGER PRIMARY KEY AUTOINCREMENT, sti TEXT UNIQUE, hash TEXT, storrelse INTEGER, endret INTEGER, feil TEXT);
CREATE TABLE IF NOT EXISTS bit (id INTEGER PRIMARY KEY, fil INTEGER REFERENCES fil(id), side INTEGER, tekst TEXT, vektor BLOB);
CREATE INDEX IF NOT EXISTS bit_fil ON bit(fil);
CREATE VIRTUAL TABLE IF NOT EXISTS ord USING fts5(sti, tekst, tokenize = "unicode61 remove_diacritics 0");
"""


class Opptatt(Stopp):
    """En annen oppdatering kjører."""


@dataclass(frozen=True)
class Treff:
    fil: str
    side: int | None
    tekst: str
    ai: bool


class Kunnskap:
    def __init__(self, db: Path, mappe: Path, k: dict):
        db.parent.mkdir(parents=True, exist_ok=True)
        self.db, self.mappe, self.k = db, mappe, k
        self.con = sqlite3.connect(db, timeout=30)
        self.con.execute("PRAGMA journal_mode = WAL")  # appen kan søke mens oppdateringen skriver
        self.con.executescript(SKJEMA)

    # ------------------------------------------------------------ oppdatering
    @contextmanager
    def laas(self):
        """SQLite-lås i egen fil. Den slippes også når prosessen dør."""
        con = sqlite3.connect(self.db.with_name("kunnskap.laas"), timeout=0, isolation_level=None)
        try:
            try:
                con.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as e:
                raise Opptatt("Kunnskapsbasen oppdateres allerede") from e
            yield
        finally:
            con.close()

    def kjorer(self) -> bool:
        try:
            with self.laas():
                return False
        except Opptatt:
            return True

    def oppdater(self) -> dict[str, int]:
        """Behandler nye, endrede og slettede filer. Gir antallet av hver."""
        with self.laas():
            sum_ = dict.fromkeys(("nye", "endret", "slettet", "ulesbare"), 0)
            while True:
                for navn, n in self._les_endringer().items():
                    sum_[navn] += n
                if not self._lag_vektorer(BUNKE * 5):  # ser etter nye filer mellom hver runde
                    return sum_

    def _les_endringer(self) -> dict[str, int]:
        if not self.mappe.is_dir():
            raise Stopp(f"Finner ikke mappen {self.mappe}. Indeksen er ikke endret")
        ut = dict.fromkeys(("nye", "endret", "slettet", "ulesbare"), 0)
        kjent = {r[0]: r[1:] for r in self.con.execute("SELECT sti, id, hash, storrelse, endret FROM fil")}
        filer = {f.relative_to(self.mappe).as_posix(): f for f in dokumenter.finn(self.mappe)}
        for sti in kjent.keys() - filer.keys():
            with self.con:
                self._slett(kjent[sti][0])
            ut["slettet"] += 1
        for sti, fil in filer.items():
            try:
                stat = fil.stat()
                gammel = kjent.get(sti)
                if gammel and gammel[2:] == (stat.st_size, stat.st_mtime_ns):
                    continue
                with fil.open("rb") as f:
                    sjekksum = hashlib.file_digest(f, "sha256").hexdigest()
            except OSError as e:  # åpen i et annet program, eller slettet nå. Prøves igjen neste gang
                log.warning("Hopper over %s: %s", sti, type(e).__name__)
                continue
            if gammel and gammel[1] == sjekksum:
                with self.con:
                    self.con.execute("UPDATE fil SET storrelse = ?, endret = ? WHERE id = ?", (stat.st_size, stat.st_mtime_ns, gammel[0]))
                continue
            log.info("Leser %s", sti)
            biter, feil = [], None
            try:
                for side, tekst in dokumenter.les(fil):
                    biter += [(side, b) for b in dokumenter.del_opp(tekst, self.k["kunnskap"]["maks_tegn"])]
                if not biter:
                    feil = "Ingen lesbar tekst. Filen er trolig skannet"
            except dokumenter.Lesefeil as e:
                feil = str(e)
            with self.con:
                if gammel:
                    self._slett(gammel[0])
                fil_id = self.con.execute("INSERT INTO fil (sti, hash, storrelse, endret, feil) VALUES (?, ?, ?, ?, ?)",
                                          (sti, sjekksum, stat.st_size, stat.st_mtime_ns, feil)).lastrowid
                for side, tekst in biter:
                    nr = self.con.execute("INSERT INTO bit (fil, side, tekst) VALUES (?, ?, ?)", (fil_id, side, tekst)).lastrowid
                    self.con.execute("INSERT INTO ord (rowid, sti, tekst) VALUES (?, ?, ?)", (nr, sti, tekst))
            ut["endret" if gammel else "nye"] += 1
            ut["ulesbare"] += bool(feil)
        return ut

    def _slett(self, fil_id: int) -> None:
        self.con.execute("DELETE FROM ord WHERE rowid IN (SELECT id FROM bit WHERE fil = ?)", (fil_id,))
        self.con.execute("DELETE FROM bit WHERE fil = ?", (fil_id,))
        self.con.execute("DELETE FROM fil WHERE id = ?", (fil_id,))

    def _lag_vektorer(self, antall: int) -> int:
        """Nyeste filer først, så en ny rapport ikke må vente på resten av mappen."""
        rader = self.con.execute("SELECT b.id, f.sti, b.tekst FROM bit b JOIN fil f ON f.id = b.fil WHERE b.vektor IS NULL ORDER BY f.id DESC, b.id LIMIT ?",
                                 (antall,)).fetchall()
        for i in range(0, len(rader), BUNKE):
            bunke = rader[i:i + BUNKE]
            vektorer = tjenester.ollama(self.k["ollama"], [f"search_document: {Path(sti).stem}\n{tekst}" for _, sti, tekst in bunke])
            with self.con:
                self.con.executemany("UPDATE bit SET vektor = ? WHERE id = ?", [(_enhet(v).tobytes(), r[0]) for v, r in zip(vektorer, bunke)])
        return len(rader)

    # ------------------------------------------------------------ søk
    def _nokkelord(self, sporsmal: str) -> list[int]:
        # 14-18 og 5-3 holdes samlet. FTS5 leser "14-18" i anførselstegn som to tall rett etter hverandre
        ord_ = [o for o in re.findall(r"\d+(?:-\d+)+|\w+", sporsmal.lower()) if o not in STOPPORD]
        if not ord_:
            return []
        # Prefiks på lengre ord tar med bøyninger: avdrag treffer avdraget
        uttrykk = " OR ".join(f'"{o}"*' if len(o) > 3 and not o[0].isdigit() else f'"{o}"' for o in ord_)
        return [r[0] for r in self.con.execute("SELECT rowid FROM ord WHERE ord MATCH ? ORDER BY rank LIMIT 40", (uttrykk,))]

    def _vektorer(self, sporsmal: str) -> list[int]:
        if self.kjorer():  # Ollama er opptatt med indeksen, og spørsmålet ville havnet bak i køen
            return []
        rader = self.con.execute("SELECT id, vektor FROM bit WHERE vektor IS NOT NULL").fetchall()
        if not rader:
            return []
        try:
            sporring = _enhet(tjenester.ollama(self.k["ollama"], [f"search_query: {sporsmal}"])[0])
        except tjenester.Tjenestefeil as e:
            log.warning("Søker bare på nøkkelord: %s", e)
            return []
        likhet = np.frombuffer(b"".join(r[1] for r in rader), dtype=np.float32).reshape(len(rader), -1) @ sporring
        return [rader[i][0] for i in np.argsort(-likhet)[:40]]

    def sok(self, sporsmal: str, antall: int) -> list[Treff]:
        """Slår sammen de to rangeringene (reciprocal rank fusion)."""
        if not sporsmal.strip():
            return []
        poeng: dict[int, float] = {}
        for liste in (self._nokkelord(sporsmal), self._vektorer(sporsmal)):
            for plass, nr in enumerate(liste):
                poeng[nr] = poeng.get(nr, 0) + 1 / (60 + plass)
        ut, sett = [], set()
        for nr in sorted(poeng, key=poeng.get, reverse=True):
            rad = self.con.execute("SELECT f.sti, b.side, b.tekst FROM bit b JOIN fil f ON f.id = b.fil WHERE b.id = ?", (nr,)).fetchone()
            if rad and (nokkel := " ".join(rad[2].split())) not in sett:  # samme dokument ligger av og til to ganger
                sett.add(nokkel)
                ut.append(Treff(*rad, ai=rad[0].startswith(f"{RAPPORTER}/")))
            if len(ut) == antall:
                break
        return ut

    # ------------------------------------------------------------ rapporter og status
    def lagre_rapport(self, fil: Path) -> Path:
        """Kopierer en rapport inn i mappen. Overskriver aldri en annen fil."""
        ut = self.mappe / RAPPORTER
        ut.mkdir(parents=True, exist_ok=True)
        maal, n = ut / fil.name, 2
        while maal.exists():
            if maal.read_bytes() == fil.read_bytes():
                return maal
            maal, n = ut / f"{fil.stem}-{n}{fil.suffix}", n + 1
        shutil.copyfile(fil, maal)
        return maal

    def status(self) -> dict:
        filer, = self.con.execute("SELECT count(*) FROM fil WHERE feil IS NULL").fetchone()
        biter, vektorer = self.con.execute("SELECT count(*), count(vektor) FROM bit").fetchone()
        return {"filer": filer, "biter": biter, "vektorer": vektorer,
                "ulesbare": self.con.execute("SELECT sti, feil FROM fil WHERE feil IS NOT NULL ORDER BY sti").fetchall()}


def _enhet(v: list[float]) -> np.ndarray:
    a = np.asarray(v, dtype=np.float32)
    return a / (np.linalg.norm(a) or 1)
