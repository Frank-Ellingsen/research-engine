"""Alt som går ut av programmet: Tavily, Gemini, Ollama og Claude Code. Nøkler leses fra miljøvariabler."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import requests

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
TAVILY = "https://api.tavily.com/search"
API_NOKLER = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class Tjenestefeil(Exception):
    """Feil med en melding som kan vises til brukeren."""


def les_json(tekst: str):
    """JSON fra et modellsvar, også når det er pakket inn i en kodeblokk eller tekst."""
    for start in (m.start() for m in re.finditer(r"[\[{]", tekst)):
        try:
            return json.JSONDecoder().raw_decode(tekst[start:])[0]
        except json.JSONDecodeError:
            continue
    raise Tjenestefeil("Modellen svarte ikke med gyldig JSON")


def _post(navn: str, url: str, timeout: float, **kw) -> dict:
    try:
        r = requests.post(url, timeout=timeout, **kw)
    except requests.RequestException as e:
        raise Tjenestefeil(f"{navn}: fikk ikke kontakt ({type(e).__name__})") from e  # aldri hele feilen: den kan vise headere
    if r.status_code != 200:
        grunn = {401: "ugyldig nøkkel", 403: "ingen tilgang", 429: "for mange kall, prøv senere", 432: "månedskvoten er brukt opp"}
        raise Tjenestefeil(f"{navn}: feil {r.status_code}, {grunn.get(r.status_code, r.text[:200])}")
    try:
        return r.json()
    except ValueError as e:
        raise Tjenestefeil(f"{navn}: uventet svar") from e


def tavily(sporsmal: str, antall: int) -> list[dict]:
    svar = _post("Tavily", TAVILY, 60, headers={"Authorization": f"Bearer {os.environ['TAVILY_API_KEY']}"},
                 json={"query": sporsmal, "max_results": antall, "search_depth": "basic"})
    return [{"tittel": t["title"], "url": t["url"], "utdrag": t["content"]} for t in svar["results"] if t.get("content")]


def gemini(konfig: dict, ledetekst: str, maalt: dict):
    """JSON-svar fra Gemini, uten Google-søk."""
    nokkel = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not nokkel:
        raise Tjenestefeil("Gemini: GEMINI_API_KEY er ikke satt")
    modeller = [konfig["modell"], *(m for m in konfig["chatmodeller"] if m != konfig["modell"])]
    for i, modell in enumerate(modeller, 1):
        try:
            svar = _post("Gemini", GEMINI.format(modell), konfig["timeout"], headers={"x-goog-api-key": nokkel},
                         json={"contents": [{"role": "user", "parts": [{"text": ledetekst}]}],
                               "generationConfig": {"responseMimeType": "application/json"}})
            break
        except Tjenestefeil:
            if i == len(modeller):
                raise
    bruk = svar.get("usageMetadata", {})
    maalt.update(tokens_inn=bruk.get("promptTokenCount"), tokens_ut=bruk.get("candidatesTokenCount"))
    try:
        return les_json("".join(d.get("text", "") for d in svar["candidates"][0]["content"]["parts"]))
    except (KeyError, IndexError) as e:
        raise Tjenestefeil("Gemini: tomt svar") from e


def ollama(konfig: dict, tekster: list[str]) -> list[list[float]]:
    ut = []
    for i in range(0, len(tekster), 16):
        svar = _post("Ollama", f"{konfig['url']}/api/embed", konfig["timeout"],
                     json={"model": konfig["modell"], "input": tekster[i:i + 16], "truncate": True})
        ut += svar.get("embeddings", [])
    if len(ut) != len(tekster):
        raise Tjenestefeil("Ollama: uventet antall vektorer")
    return ut


def ollama_chat(konfig: dict, system: str, ledetekst: str, maalt: dict) -> Iterator[str]:
    """Strømmer svaret fra den lokale chatmodellen."""
    try:
        with requests.post(f"{konfig['url']}/api/chat", timeout=konfig["timeout"], stream=True,
                           json={"model": konfig["chatmodell"], "think": False, "options": {"num_ctx": 8192, "num_predict": 600, "temperature": 0.1},
                                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": ledetekst}]}) as r:
            if r.status_code != 200:
                raise Tjenestefeil(f"Ollama: feil {r.status_code}, {r.text[:200]}")
            for linje in r.iter_lines():
                del_ = json.loads(linje) if linje else {}
                if del_.get("error"):
                    raise Tjenestefeil(f"Ollama: {del_['error']}")
                if tekst := del_.get("message", {}).get("content"):
                    yield tekst
                if del_.get("done"):
                    maalt.update(tokens_inn=del_.get("prompt_eval_count"), tokens_ut=del_.get("eval_count"))
    except requests.RequestException as e:
        raise Tjenestefeil(f"Ollama: fikk ikke kontakt ({type(e).__name__})") from e


def gemini_chat(konfig: dict, system: str, ledetekst: str, maalt: dict) -> Iterator[str]:
    """Strømmer et svar fra Gemini, uten Google-søk. Prøver neste modell når en er opptatt og ikke har begynt å svare."""
    nokkel = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not nokkel:
        raise Tjenestefeil("Gemini: GEMINI_API_KEY er ikke satt")
    feil = ""
    for modell in konfig["chatmodeller"]:
        startet = False
        try:
            with requests.post(GEMINI.format(modell).replace(":generateContent", ":streamGenerateContent?alt=sse"), stream=True,
                               timeout=konfig["chat_timeout"], headers={"x-goog-api-key": nokkel},
                               json={"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": ledetekst}]}],
                                     "generationConfig": {"temperature": 0.1, "maxOutputTokens": 4000}}) as r:
                if r.status_code != 200:
                    feil = {429: "for mange kall, prøv senere", 503: "opptatt"}.get(r.status_code, f"feil {r.status_code}")
                    continue
                for linje in r.iter_lines():
                    if not linje.startswith(b"data:"):
                        continue
                    del_ = json.loads(linje[5:])
                    bruk = del_.get("usageMetadata", {})
                    maalt.update(tokens_inn=bruk.get("promptTokenCount"), tokens_ut=bruk.get("candidatesTokenCount"))
                    for kandidat in del_.get("candidates", []):
                        for bit in kandidat.get("content", {}).get("parts", []):
                            if bit.get("text") and not bit.get("thought"):
                                startet = True
                                yield bit["text"]
        except requests.RequestException as e:
            feil = f"fikk ikke kontakt ({type(e).__name__})"  # aldri hele feilen: den kan vise headere
            if startet:
                raise Tjenestefeil(f"Gemini: svaret ble avbrutt, {feil}") from None
            continue
        if startet:
            return
        feil = "tomt svar"
    raise Tjenestefeil(f"Gemini: {feil}. Prøv igjen, eller velg Claude")


def claude(konfig: dict, system: str, ledetekst: str, maalt: dict, websok: bool = False) -> str:
    """Ett kall til Claude Code med abonnementet. Uten verktøy, bortsett fra websøk når det er bedt om."""
    program = shutil.which("claude")
    if not program:
        raise Tjenestefeil("Fant ikke Claude Code. Installer det, og logg inn med Pro-kontoen")
    miljo = {k: v for k, v in os.environ.items() if k not in API_NOKLER}  # ellers kan kallet bli fakturert på API-et
    verktoy = ["--tools", "WebSearch", "--allowedTools", "WebSearch", "--max-turns", "25"] if websok else ["--tools", "", "--max-turns", "1"]
    with tempfile.TemporaryDirectory() as mappe:  # tom mappe: ingen CLAUDE.md eller prosjektfiler blir med
        fil = Path(mappe) / "system.txt"  # fil, fordi linjeskift og anførselstegn ikke overlever claude.cmd på Windows
        fil.write_text(system, encoding="utf-8")
        try:
            p = subprocess.run([program, "-p", "--model", konfig["modell"], "--output-format", "json", "--system-prompt-file", str(fil),
                                "--safe-mode", "--strict-mcp-config", "--no-session-persistence", *verktoy],
                               input=ledetekst, capture_output=True, encoding="utf-8", errors="replace",
                               env=miljo, cwd=mappe, timeout=konfig["timeout"])
        except subprocess.TimeoutExpired as e:
            raise Tjenestefeil(f"Claude svarte ikke innen {konfig['timeout']} sekunder") from e
    try:
        svar = json.loads(p.stdout)
    except ValueError as e:
        raise Tjenestefeil(f"Claude Code feilet: {(p.stderr or p.stdout).strip()[:300]}") from e
    bruk = svar.get("usage") or {}
    maalt.update(tokens_inn=sum(bruk.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
                 tokens_ut=bruk.get("output_tokens"), usd_estimat=svar.get("total_cost_usd"))
    if svar.get("is_error") or p.returncode or not svar.get("result"):
        raise Tjenestefeil(f"Claude: {svar.get('result') or svar.get('subtype') or 'ukjent feil'}")
    return svar["result"]
