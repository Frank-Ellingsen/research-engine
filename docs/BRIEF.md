# Brief: Research Engine

## Mål
Kildebelagte researchrapporter for Frank med én kommando, innenfor Claude Pro, gratisnivået til Gemini og lokal Ollama.

## Ferdig når
- [ ] python -m research "tema" lager én Markdown-rapport der alle kildenumre finnes i kildelisten
- [ ] En kjøring med Tavily bruker høyst ett Claude-kall, og stopper før det hvis en vinkel mangler kilder
- [ ] Samme søk to ganger bruker mellomlageret og ikke Tavily
- [ ] Rapporten er kontrollert mot kildene på tre ulike temaer
- [ ] Appen svarer på spørsmål fra `local knowledge base` med fil og side
- [ ] En rapport kan lagres i kunnskapsbasen fra appen og blir søkbar

## Input
- Gemini API uten Google-søk (GEMINI_API_KEY) og Tavily (TAVILY_API_KEY), begge som miljøvariabler
- Ollama med nomic-embed-text
- Claude Code innlogget med Pro
- Kunnskapsbasen `local knowledge base`, og valgfri mappe med egne PDF-, DOCX-, MD- og TXT-filer

## Ikke en del av prosjektet
- Betalte API-kall
- PowerPoint, Excel og MCP-koblinger i versjon 1
- Data fra arbeidsgiver

## Krever godkjenning
- Sende utdrag fra lokale filer til Claude, eller til Gemini i chatten

## Dataklassifisering
Temaet og spørsmålene sendes til Gemini og Tavily, som kan bruke dem til å forbedre tjenestene sine. Bruk bare offentlige temaer.

## Første steg
Kjør python -m research --sjekk, og deretter første rapport
