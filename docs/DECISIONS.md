# Beslutninger

Nyeste øverst. Én oppføring per valg som er dyrt å gjøre om.

## 2026-12-21: Tavily til søk, ikke Gemini med Google-søk
- Valg: Tavily søker. Claude Code sitt websøk er reserven. Gemini brukes uten søk, til plan og kontroll
- Begrunnelse: Vilkårene for Google-søk i Gemini forbyr mellomlagring og analyse av treffene, og det er dette programmet gjør

## 2026-12-21: Ett Claude-kall per rapport, uten parallelle agenter
- Valg: Python styrer stegene. Claude skriver bare, uten verktøy, og bare når alle vinklene har nok kilder
- Begrunnelse: `claude -p` trekker av samme Pro-kvote som chat og koding

## 2026-12-21: SQLite uten DuckDB
- Valg: Mellomlager og logg ligger i SQLite
- Begrunnelse: Noen hundre rader per måned. DuckDB kan lese SQLite-filen direkte hvis det trengs analyse senere

## 2026-12-21: Prosjektet opprettet
- Valg: generell, Avklares
- Begrunnelse: Kildebelagte researchrapporter for Frank med én kommando, innenfor Claude Pro, gratisnivået til Gemini og lokal Ollama.
