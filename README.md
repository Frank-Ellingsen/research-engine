# Research Engine

Portefølje: https://frank-ellingsen.github.io/datafrank.github.io/

Lager en kildebelagt rapport fra ett tema: `python -m research "DuckDB mot SQLite for lokal analyse"`.

| Steg | Tjeneste |
|---|---|
| Lager søkespørsmål for tre vinkler | Gemini, gratisnivået |
| Søker på nettet | Tavily, eller Claude Code |
| Fjerner dubletter og velger de mest relevante kildene | Ollama, lokalt |
| Stopper hvis en vinkel har for få kilder | Python |
| Skriver rapporten | Claude Code med Pro, ett kall |
| Kontrollerer kildenumre og påstander | Python og Gemini |

## Kom i gang
```powershell
cd C:\dev\research-engine
conda env create -f environment.yml
conda activate research-engine
python -m pytest -q
python -m research --sjekk
```

Claude Code må være installert og logget inn med Pro. Programmet fjerner `ANTHROPIC_API_KEY` fra kallet, så det ikke blir fakturert på API-et.

## Appen
```powershell
python -m streamlit run streamlit_app.py
```

| Side | Hva den gjør |
|---|---|
| Chat | Svarer på spørsmål ut fra dokumentene i `local knowledge base`, med fil og side. Gemini er standard og raskest, Claude er alternativet, og lokal modell er privat, men treg. Gemini og Claude får utdragene bare når du har sett dem og sagt ja, og du kan si ja for resten av økten |
| Research | Lager en rapport. **Lagre i kunnskapsbasen** legger den i `local knowledge base\research` og oppdaterer indeksen |
| Kunnskapsbase | Oppdaterer indeksen, og viser filer uten lesbar tekst |

Indeksen ligger i `data\kunnskap.db` og bygges fra filene. Første gang tar flere timer på CPU, men nøkkelordsøk virker så snart en fil er lest. En avbrutt oppdatering fortsetter der den slapp. Skannede PDF-er må gjennom OCR først.

Mappen `local knowledge base` er holdt utenfor Git. Den kan inneholde dokumenter som ikke kan publiseres.

## Nøkler
De leses fra miljøvariabler i Windows. `.env` brukes ikke.

| Variabel | Uten den |
|---|---|
| `GEMINI_API_KEY` (eller `GOOGLE_API_KEY`) | Faste søkespørsmål, og ingen kontroll av påstandene |
| `TAVILY_API_KEY` ([gratis konto](https://app.tavily.com)) | Claude Code søker, med tre ekstra kall på Pro-kvoten |

Sett en nøkkel slik, og åpne et nytt terminalvindu etterpå:
```powershell
[Environment]::SetEnvironmentVariable("TAVILY_API_KEY", (Read-Host "Nøkkel"), "User")
```

## Bruk
```powershell
python -m research "tema"                       # rapporten havner i rapporter\
python -m research "tema" --sok claude          # søk uten Tavily
python -m research "tema" --filer C:\sti\notater  # ta med egne PDF-, DOCX-, MD- og TXT-filer
python -m research --oppdater                    # oppdater kunnskapsbasen uten appen
python -m research --forbruk                    # kall og tokens per måned
```

Tema og søk sendes til Gemini og Tavily, og Tavily kan bruke dem til å trene modeller. **Bruk bare offentlige temaer.** Egne filer behandles av Ollama. Utdrag sendes til Claude bare når du svarer ja, og aldri til Tavily. Chatten i appen kan også sende utdrag til Gemini, etter ditt ja.

Vinkler, grenser og modeller står i `config.toml`. Omfang står i [docs/BRIEF.md](docs/BRIEF.md), og valg i [docs/DECISIONS.md](docs/DECISIONS.md).
