# Research Engine

Kildebelagte researchrapporter for Frank med én kommando, innenfor Claude Pro, gratisnivået til Gemini og lokal Ollama.

- Stack: Python (Conda), requests, SQLite, NumPy, Streamlit. Tavily, Gemini, Ollama og Claude Code kalles bare fra `research/tjenester.py`
- Fase og neste steg: se `project.json`
- Omfang og ferdig-kriterier: les `docs/BRIEF.md` før større endringer

## Kommandoer
- Miljø: `conda env create -f environment.yml`, så `conda activate research-engine`
- Test: `python -m pytest -q` (går aldri på nett)
- Oppsett: `python -m research --sjekk`
- App: `python -m streamlit run streamlit_app.py`. Kunnskapsbase: `python -m research --oppdater` (bare lokalt, tar timer første gang)
- Rapport: `python -m research "tema"`. Bruker kvote hos Tavily, Gemini og Claude Pro, så spør først

## Arbeidsmåte
- Les relevant kode og foreslå en plan før endringer som berører flere filer.
- Lag minste løsning som virker. Ingen abstraksjoner for fremtidige behov.
- Bruk Python eller SQL når logikken er fast, ikke språkmodellkall.
- Kjør testene etter endringer, og vis resultatet. Endre aldri en test bare for å få den grønn.
- Før valg som er dyre å gjøre om, i `docs/DECISIONS.md`.
- Commit små, avgrensede endringer med `feat:`, `fix:`, `docs:` eller `refactor:`.

## Krever godkjenning
- Sende utdrag fra lokale filer til Claude, eller til Gemini i chatten. Appen spør, og brukeren kan si ja for resten av økten

## Data
- `local knowledge base/` og `data/` skal aldri i Git.
- Temaet og spørsmålene sendes til Gemini og Tavily, som kan bruke dem til å forbedre tjenestene sine. Bruk bare offentlige temaer.
- Nøkler leses fra miljøvariabler. Skriv dem aldri ut, og aldri i kode, logger eller Git.
- Utdrag fra lokale filer går aldri til Tavily, og til Gemini bare fra chatten etter godkjenning. Rapporter med `--filer` bruker fortsatt ikke Gemini på utdragene.
- Bruk aldri Google-søk gjennom Gemini her: vilkårene forbyr mellomlagring og analyse av treffene.
