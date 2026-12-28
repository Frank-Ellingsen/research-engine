"""Kommandolinjen: python -m research "tema" """
import argparse
import logging
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import requests

from .kunnskap import Kunnskap
from .lager import Lager
from .motor import Stopp, kjor
from .tjenester import API_NOKLER, Tjenestefeil

ROT = Path(__file__).resolve().parents[1]


def velg_leverandor(valg: str) -> str:
    if valg == "auto":
        return "tavily" if os.environ.get("TAVILY_API_KEY") else "claude"
    if valg == "tavily" and not os.environ.get("TAVILY_API_KEY"):
        raise Stopp("TAVILY_API_KEY er ikke satt. Se README.md, eller bruk --sok claude")
    return valg


def sjekk(k: dict) -> bool:
    """Viser hva som er klart. Bruker ingen kvote, og viser aldri nøklene."""
    def linje(ok, tekst):
        print(f"  {'OK    ' if ok else 'MANGLER'} {tekst}")
        return bool(ok)

    claude = shutil.which("claude")
    if claude:
        versjon = subprocess.run([claude, "--version"], capture_output=True, encoding="utf-8", errors="replace", timeout=60).stdout.strip()
    ok = linje(claude, f"Claude Code {versjon}" if claude else "Claude Code (påkrevd)")
    linje(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"), "GEMINI_API_KEY (uten den: faste spørsmål og ingen påstandskontroll)")
    linje(os.environ.get("TAVILY_API_KEY"), "TAVILY_API_KEY (uten den: Claude Code søker, og bruker mer av Pro-kvoten)")
    try:
        modeller = [m["name"] for m in requests.get(f"{k['ollama']['url']}/api/tags", timeout=5).json()["models"]]
        linje(any(m.split(":")[0] == k["ollama"]["modell"].split(":")[0] for m in modeller), f"Ollama med {k['ollama']['modell']}")
        linje(k["ollama"]["chatmodell"] in modeller, f"Ollama med {k['ollama']['chatmodell']} (lokale svar i chatten)")
    except (requests.RequestException, KeyError, ValueError):
        linje(False, f"Ollama på {k['ollama']['url']} (uten den: enklere utvalg av kilder)")
    if any(os.environ.get(n) for n in API_NOKLER):
        print("  Merk    ANTHROPIC_API_KEY er satt. Den holdes utenfor, så Claude bruker Pro-innloggingen")
    return ok


def godkjenn(kilder) -> bool:
    print("\nDisse utdragene fra egne filer sendes til Claude:")
    for x in kilder:
        print(f"  {x.url}: {' '.join(x.utdrag.split())[:100]}")
    try:
        return input("Send dem? (ja/nei) ").strip().lower() in ("ja", "j")
    except EOFError:
        return False


def main() -> int:
    for strom in (sys.stdout, sys.stderr):
        strom.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="python -m research", description="Lager en kildebelagt rapport. Bruk bare offentlige temaer.")
    p.add_argument("tema", nargs="?")
    p.add_argument("--sok", choices=["auto", "tavily", "claude"], help="overstyrer config.toml")
    p.add_argument("--filer", type=Path, help="mappe med egne PDF-, DOCX-, MD- og TXT-filer")
    p.add_argument("--sjekk", action="store_true", help="vis hva som er satt opp")
    p.add_argument("--forbruk", action="store_true", help="vis kall per måned")
    p.add_argument("--oppdater", action="store_true", help="oppdater indeksen over kunnskapsbasen")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        k = tomllib.loads((ROT / "config.toml").read_text(encoding="utf-8"))
        if a.sjekk:
            return 0 if sjekk(k) else 1
        if a.oppdater:
            kb = Kunnskap(ROT / "data" / "kunnskap.db", ROT / k["kunnskap"]["mappe"], k)
            print(", ".join(f"{navn}: {n}" for navn, n in kb.oppdater().items()))
            return 0
        lager = Lager(ROT / "data" / "research.db")
        if a.forbruk:
            print("Måned    Tjeneste  Kall  Feil  Tokens inn  Tokens ut  USD etter API-pris (ikke fakturert)")
            for r in lager.forbruk():
                print(f"{r[0]:8} {r[1]:8} {r[2]:5} {r[3]:5} {r[4]:11} {r[5]:10}  {r[6]}")
            return 0
        if not a.tema or not a.tema.strip():
            p.error("skriv et tema, for eksempel: python -m research \"DuckDB mot SQLite for lokal analyse\"")
        if a.filer and not a.filer.is_dir():
            raise Stopp(f"Finner ikke mappen {a.filer}")
        fil, merknader = kjor(k, lager, a.tema.strip(), velg_leverandor(a.sok or k["sok"]["leverandor"]), ROT / "rapporter", a.filer, godkjenn)
    except (Stopp, Tjenestefeil, tomllib.TOMLDecodeError) as e:
        print(f"Stoppet: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Avbrutt", file=sys.stderr)
        return 130
    print(f"\nRapport: {fil}")
    for m in merknader:
        print(f"  Merknad: {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
