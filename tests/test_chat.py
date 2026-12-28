import json

import pytest
import requests

from research import chat, tjenester
from research.kunnskap import Treff
from research.lager import Lager

TREFF = [Treff("lov.pdf", 4, "Avdrag skal betales.", False), Treff("research/r.md", None, "Oppsummert.", True)]


def test_ledetekst_har_kilde_side_og_ai_merke():
    system, tekst = chat.ledetekst("Hva med avdrag?", TREFF, [])
    assert "[1] lov.pdf, s. 4\nAvdrag skal betales." in tekst
    assert "[2] research/r.md (rapport skrevet av en språkmodell, ikke primærkilde)" in tekst
    assert tekst.rstrip().endswith("Hva med avdrag?") and "ikke" in system


def test_historikk_er_med_og_kort():
    _, tekst = chat.ledetekst("Og fylker?", TREFF, [("user", "Hva med avdrag?"), ("assistant", "x" * 5000)])
    assert "Hva med avdrag?" in tekst and len(tekst) < 2500


def test_korte_oppfolginger_soker_med_forrige_sporsmal():
    h = [("user", "Hvordan beregnes minimumsavdrag?"), ("assistant", "Slik.")]
    assert "minimumsavdrag" in chat.soketekst("Og for fylker?", h)
    ny = "Hvilke terskelverdier gjelder for offentlige anskaffelser i år?"
    assert chat.soketekst(ny, h) == ny


def test_ugyldige_kildenumre_blir_merknad():
    assert chat.merknader("Ja [1].", TREFF) == []
    assert "7" in chat.merknader("Ja [7].", TREFF)[0]
    assert chat.merknader("Ja.", TREFF)
    assert chat.merknader(chat.IKKE_FUNNET, TREFF) == []


def test_lokalt_svar_stromer_og_logges(monkeypatch):
    linjer = [{"message": {"content": "", "thinking": "hm"}}, {"message": {"content": "Ja "}}, {"message": {"content": "[1]."}},
              {"message": {"content": ""}, "done": True, "prompt_eval_count": 9, "eval_count": 3}]

    class Svar:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def iter_lines(self): return (json.dumps(x).encode() for x in linjer)

    sendt = {}
    monkeypatch.setattr(requests, "post", lambda url, **kw: sendt.update(url=url, **kw) or Svar())
    lager = Lager(":memory:")
    k = {"ollama": {"url": "http://x", "chatmodell": "m", "timeout": 5}}
    assert "".join(chat.svar_lokalt(k, lager, "s", "t")) == "Ja [1]."
    assert sendt["url"] == "http://x/api/chat" and sendt["json"]["think"] is False
    assert lager.con.execute("SELECT tjeneste, formaal, tokens_ut FROM kall").fetchall() == [("ollama", "chat", 3)]


def test_ollama_nede_gir_forstaaelig_feil(monkeypatch):
    def post(*a, **kw):
        raise requests.ConnectionError("x")
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(tjenester.Tjenestefeil, match="Ollama"):
        list(tjenester.ollama_chat({"url": "http://x", "chatmodell": "m", "timeout": 5}, "s", "t", {}))
