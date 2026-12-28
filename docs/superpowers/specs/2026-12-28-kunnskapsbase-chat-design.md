# Design: kunnskapsbase og chat

Godkjent 2026-12-28. Endret samme dag: chatten skal være rask, så Gemini er standard.

## Hensikt
Stille spørsmål til dokumentene i `local knowledge base`, og la ferdige researchrapporter gå inn i samme base.

## Mål
- Streamlit-app på egen maskin med tre faner: Chat, Research og Kunnskapsbase
- Svar på norsk med fil og side. Appen sier fra når dokumentene ikke dekker spørsmålet
- Rapporter lagres i `local knowledge base/research/` med ett klikk, og indekseres
- Oppdatering behandler bare nye, endrede og slettede filer, og viser filer uten lesbar tekst
- `--filer` leser også PDF og DOCX, og lange avsnitt deles i stedet for å kuttes

## Ikke mål
- OCR av skannede filer
- Nedlasting av nettsidene og PDF-ene en rapport viser til
- Flere brukere eller tilgang fra nettet

## Skal aldri skje
- Dokumenter fra mappen havner i Git eller hos Tavily
- Utdrag sendes til Gemini eller Claude uten at brukeren har sagt ja, enten for spørsmålet eller for økten
- En rapport skrevet av en språkmodell fremstår som primærkilde

## Tilnærminger
| Valg | Avveining |
|---|---|
| **SQLite med vektorer og FTS5, Streamlit (valgt)** | Få avhengigheter. Full gjennomgang av vektorene er raskt nok for noen titusen biter |
| Chroma og Streamlit | Tung avhengighet, og nøkkelordsøk må lages ved siden av |
| Egen nettside mot lokal server | Mer kode for samme resultat |

## Valg
- Embedding: `nomic-embed-text` i Ollama. Chat: Gemini som standard, Claude (haiku) eller `qwen3:1.7b` lokalt
- Rangering: vektorsøk og nøkkelordsøk slås sammen med reciprocal rank fusion
- Indeksen ligger i `data/kunnskap.db` og kan alltid bygges på nytt fra filene
