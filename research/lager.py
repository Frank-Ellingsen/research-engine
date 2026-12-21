"""SQLite: mellomlager for søk og logg over kjøringer og modellkall."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

SKJEMA = """
CREATE TABLE IF NOT EXISTS kjoring (id INTEGER PRIMARY KEY, tema TEXT, startet TEXT, status TEXT, rapport TEXT);
CREATE TABLE IF NOT EXISTS kall (id INTEGER PRIMARY KEY, kjoring INTEGER REFERENCES kjoring(id), tid TEXT, tjeneste TEXT,
    formaal TEXT, sekunder REAL, tokens_inn INTEGER, tokens_ut INTEGER, usd_estimat REAL, feil TEXT);
CREATE TABLE IF NOT EXISTS sok (leverandor TEXT, sporsmal TEXT, hentet TEXT, treff TEXT, PRIMARY KEY (leverandor, sporsmal));
"""


def _naa() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Lager:
    def __init__(self, fil: Path | str):
        if fil != ":memory:":
            Path(fil).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(fil)
        self.con.executescript(SKJEMA)
        self.kjoring: int | None = None

    def start(self, tema: str) -> None:
        with self.con:
            self.kjoring = self.con.execute("INSERT INTO kjoring (tema, startet, status) VALUES (?, ?, 'startet')", (tema, _naa())).lastrowid

    def slutt(self, status: str, rapport: str = "") -> None:
        with self.con:
            self.con.execute("UPDATE kjoring SET status = ?, rapport = ? WHERE id = ?", (status, rapport, self.kjoring))

    @contextmanager
    def kall(self, tjeneste: str, formaal: str):
        """Logger ett kall, også når det feiler. Fyll inn tokens_inn, tokens_ut og usd_estimat i ordboken."""
        maalt, start, feil = {}, time.monotonic(), None
        try:
            yield maalt
        except Exception as e:
            feil = str(e)[:500]
            raise
        finally:
            with self.con:
                self.con.execute(
                    "INSERT INTO kall (kjoring, tid, tjeneste, formaal, sekunder, tokens_inn, tokens_ut, usd_estimat, feil) VALUES (?,?,?,?,?,?,?,?,?)",
                    (self.kjoring, _naa(), tjeneste, formaal, round(time.monotonic() - start, 2),
                     maalt.get("tokens_inn"), maalt.get("tokens_ut"), maalt.get("usd_estimat"), feil))

    def hent_sok(self, leverandor: str, sporsmal: str, dager: int) -> list[dict] | None:
        grense = (datetime.now() - timedelta(days=dager)).isoformat(timespec="seconds")
        rad = self.con.execute("SELECT treff FROM sok WHERE leverandor = ? AND sporsmal = ? AND hentet >= ?",
                               (leverandor, sporsmal, grense)).fetchone()
        return json.loads(rad[0]) if rad else None

    def lagre_sok(self, leverandor: str, sporsmal: str, treff: list[dict]) -> None:
        with self.con:
            self.con.execute("INSERT OR REPLACE INTO sok VALUES (?, ?, ?, ?)",
                             (leverandor, sporsmal, _naa(), json.dumps(treff, ensure_ascii=False)))

    def forbruk(self) -> list[tuple]:
        return self.con.execute("""SELECT substr(tid, 1, 7), tjeneste, count(*), sum(feil IS NOT NULL), coalesce(sum(tokens_inn), 0),
            coalesce(sum(tokens_ut), 0), round(coalesce(sum(usd_estimat), 0), 2) FROM kall GROUP BY 1, 2 ORDER BY 1 DESC, 2""").fetchall()
