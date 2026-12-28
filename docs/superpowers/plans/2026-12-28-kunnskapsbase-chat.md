# Kunnskapsbase og chat: plan

**Goal:** Chat mot dokumentene i `local knowledge base`, der ferdige rapporter kan lagres og indekseres.
**Architecture:** `dokumenter.py` leser filer til biter med side. `kunnskap.py` eier indeksen og søket. `chat.py` lager svar. `app.py` er bare skjerm.
**Tech Stack:** Python 3.12, SQLite (FTS5), NumPy, pypdf, python-docx, Streamlit, Ollama
**Spec:** `docs/superpowers/specs/2026-12-28-kunnskapsbase-chat-design.md`

## Global Constraints
- Tjenester kalles bare fra `research/tjenester.py`. Testene går aldri på nett
- Utdrag fra lokale filer går aldri til Gemini eller Tavily, og til Claude bare etter ja
- Ingen eksisterende test endres for å bli grønn

## Review Focus
1. Skannet eller ødelagt PDF: føres opp som ulesbar, og resten av oppdateringen fortsetter
2. Oppdatering avbrutt midtveis eller Ollama nede: ferdige filer beholdes, og neste kjøring fortsetter
3. Søketekst med tegn som FTS5 tolker (`§ 14-18`, `"`): ingen feil
4. Tomt eller urelatert spørsmål: modellen blir ikke spurt uten treff
5. Samme fil to ganger: like biter gir bare ett treff

## Task 1: Lese filer
Filer: `research/dokumenter.py`, `research/motor.py` (`les_filer`), `tests/test_dokumenter.py`
- [ ] `les(fil: Path) -> list[tuple[int | None, str]]` (side, tekst). Kaster `Lesefeil`
- [ ] `del_opp(tekst: str, tegn: int) -> list[str]`: hele avsnitt, og lange avsnitt deles ved ordskille. Ingen tekst går tapt
- [ ] `les_filer` bruker begge, også for PDF og DOCX

## Task 2: Indeks og søk
Filer: `research/kunnskap.py`, `tests/test_kunnskap.py`
- [ ] `Kunnskap(db, mappe, k)` med `oppdater(framdrift=None) -> dict` (nye, endret, slettet, ulesbare, uendret), `sok(sporsmal, antall) -> list[Treff]`, `status()`
- [ ] `lagre_rapport(fil: Path) -> Path` kopierer til `research/` uten å overskrive
- [ ] `Treff(fil, side, tekst, ai)`: `ai` er sann for filer under `research/`

## Task 3: Svar
Filer: `research/chat.py`, `research/tjenester.py` (`ollama_chat`), `tests/test_chat.py`
- [ ] `ledetekst(sporsmal, treff, historikk) -> tuple[str, str]`
- [ ] `svar_lokalt(...) -> Iterator[str]` strømmer, `svar_claude(...) -> str`
- [ ] `ollama_chat(konfig, system, ledetekst) -> Iterator[str]`

## Task 4: App
Filer: `app.py`, `tests/test_app.py` (Streamlit AppTest)
- [ ] Chat, Research og Kunnskapsbase. Claude krever ja etter at utdragene er vist

## Task 5: Ekte filer og dokumentasjon
- [ ] Indekser mappen, still spørsmål med kjent svar, prøv appen i nettleseren
- [ ] README, CLAUDE.md, DECISIONS.md, BRIEF.md og project.json
