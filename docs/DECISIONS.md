# Beslutninger

Nyeste øverst. Én oppføring per valg som er dyrt å gjøre om.

## 2026-12-28: Chatten bruker Gemini som standard, og utdrag kan sendes dit
- Valg: Gemini, Claude (haiku) eller lokal modell. Endrer regelen om at lokale utdrag aldri går til Gemini, men bare for chatten og bare etter godkjenning
- Begrunnelse: Chatten skal være rask. Den lokale modellen brukte over 90 sekunder og svarte feil i første prøve
- Følge: Google kan bruke innhold på gratisnivået til å forbedre tjenestene sine. Bruk Claude eller lokal modell for dokumenter der det ikke er greit

## 2026-12-28: Kunnskapsbasen ligger i SQLite, ikke i en vektordatabase
- Valg: Vektorer og FTS5 i `data/kunnskap.db`. De to rangeringene slås sammen
- Begrunnelse: NumPy går gjennom noen titusen vektorer på under et sekund. Nøkkelordsøk trengs uansett for paragrafnumre, og Chroma er en tung avhengighet
- Følge: Bytte av embeddingmodell eller `maks_tegn` krever ny indeks, og det tar timer

## 2026-12-28: qwen3:1.7b svarer lokalt, ikke qwen3:4b
- Valg: `chatmodell` i config.toml
- Begrunnelse: Målt på denne maskinen. qwen3:4b skriver resonnementet sitt selv om det er slått av, med rundt 5 tokens i sekundet. qwen3:1.7b svarer direkte med rundt 10
- Svakhet: I første prøve oppga den vilkårene for å meldes ut av ROBEK som vilkår for å meldes inn. Appen viser derfor utdragene først og et forbehold ved lokale svar. Bruk Claude når svaret skal tolke regler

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
