"""Går aldri på nett og bruker ingen kvote. Alle tjenester er erstattet."""
import json
import subprocess
import tomllib
from pathlib import Path

import pytest
import requests

from research import motor, tjenester
from research.lager import Lager

ROT = Path(__file__).resolve().parents[1]
RAPPORT = "## Konklusjon\nDuckDB er raskest på analyse [1, 2]. SQLite passer til transaksjoner [9]."


@pytest.fixture
def k():
    return tomllib.loads((ROT / "config.toml").read_text(encoding="utf-8"))


@pytest.fixture
def verden(monkeypatch):
    """Falske tjenester. Teller kall og kan stilles om i testen."""
    v = {"tavily": 0, "claude": [], "gemini": [], "treff": lambda s, i: {"tittel": f"T{i}", "url": f"https://s{i}.no/{abs(hash(s))}", "utdrag": f"{s} {i}"},
         "rapport": RAPPORT, "kontroll": []}

    def tavily(s, antall):
        v["tavily"] += 1
        return [v["treff"](s, i) for i in range(antall)]

    def gemini(konfig, tekst, m):
        v["gemini"].append(tekst)
        return v["kontroll"] if "KILDEUTDRAG" in tekst else {n: [f"{n} {i}" for i in range(5)] for n in ("teknisk", "alternativer", "sikkerhet")}

    def claude(konfig, system, tekst, m, websok=False):
        v["claude"].append(tekst)
        return v["rapport"]

    def ollama(konfig, tekster):  # ulike retninger, så ingen regnes som like
        return [[1.0 if j == i % 97 else 0.01 for j in range(97)] for i, _ in enumerate(tekster)]

    for navn, f in {"tavily": tavily, "gemini": gemini, "claude": claude, "ollama": ollama}.items():
        monkeypatch.setattr(tjenester, navn, f)
    monkeypatch.setattr(requests, "post", lambda *a, **kw: pytest.fail("Testen prøvde å gå på nett"))
    return v


def test_hele_kjoringen(k, verden, tmp_path):
    lager = Lager(":memory:")
    fil, merknader = motor.kjor(k, lager, "DuckDB/SQLite: hva nå?", "tavily", tmp_path)
    tekst = fil.read_text(encoding="utf-8")
    assert merknader == [] and len(verden["claude"]) == 1 and verden["tavily"] == 15
    kildeliste = tekst.split("## Kilder")[1]
    assert [linje.split(".")[0] for linje in kildeliste.strip().splitlines()] == ["1", "2", "9"]  # bare de som er brukt
    motor.kjor(k, lager, "DuckDB/SQLite: hva nå?", "tavily", tmp_path)
    assert verden["tavily"] == 15  # andre gang kommer fra mellomlageret
    assert {r[1]: r[2] for r in lager.forbruk()} == {"tavily": 15, "gemini": 4, "claude": 2, "ollama": 2}


def test_stopper_for_claude_naar_en_vinkel_mangler_kilder(k, verden, tmp_path, monkeypatch):
    ekte = tjenester.tavily

    def tavily(s, antall):
        if s.startswith("sikkerhet"):
            raise tjenester.Tjenestefeil("Tavily: feil 429")
        return ekte(s, antall)

    monkeypatch.setattr(tjenester, "tavily", tavily)
    lager = Lager(":memory:")
    with pytest.raises(motor.Stopp, match="Sikkerhet og etterlevelse: 0 kilder"):
        motor.kjor(k, lager, "t", "tavily", tmp_path)
    assert verden["claude"] == [] and list(tmp_path.iterdir()) == []
    assert lager.con.execute("SELECT status FROM kjoring").fetchone()[0].startswith("stoppet")


def test_kilder_fra_ett_nettsted_er_ikke_nok(k, verden, tmp_path):
    verden["treff"] = lambda s, i: {"tittel": "T", "url": f"https://samme.no/{s}/{i}", "utdrag": "x"}
    with pytest.raises(motor.Stopp, match="1 nettsteder"):
        motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path)


def test_oppdiktet_kilde_og_ustottet_pastand_blir_merknader(k, verden, tmp_path):
    verden["rapport"], verden["kontroll"] = "A [1]. B [99].", [{"kilde": 1, "pastand": "A", "problem": "står ikke der"}]
    fil, merknader = motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path)
    assert merknader == ["Viser til kilde 99, som ikke finnes.", "Kilde 1: «A» står ikke der"]
    assert "Merknader fra kontrollen" in fil.read_text(encoding="utf-8")
    verden["rapport"] = "Ingen kilder."
    assert "Ikke bruk den" in motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path)[1][0]


def test_virker_uten_gemini_og_ollama(k, verden, tmp_path, monkeypatch):
    def nede(*a, **kw):
        raise tjenester.Tjenestefeil("nede")

    monkeypatch.setattr(tjenester, "gemini", nede)
    monkeypatch.setattr(tjenester, "ollama", nede)
    _, merknader = motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path)
    assert merknader == ["Påstandene er ikke kontrollert mot kildene (nede)."]


def test_lokale_filer_krever_godkjenning_og_gaar_aldri_til_gemini(k, verden, tmp_path):
    (tmp_path / "inn").mkdir()
    (tmp_path / "inn" / "notat.md").write_text("HEMMELIG notat", encoding="utf-8")
    with pytest.raises(motor.Stopp, match="ikke godkjent"):
        motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path / "ut", tmp_path / "inn")
    assert verden["claude"] == []
    motor.kjor(k, Lager(":memory:"), "t", "tavily", tmp_path / "ut", tmp_path / "inn", lambda _: True)
    assert "HEMMELIG" in verden["claude"][0] and not any("HEMMELIG" in t or "RAPPORT" in t for t in verden["gemini"])


def test_dubletter_fjernes(k, verden, monkeypatch):
    a, b, c = (motor.Kilde("teknisk", "T", u, "x") for u in ("https://www.a.no/s/", "https://a.no/s", "https://b.no/s"))
    assert len(motor.velg(k, Lager(":memory:"), "t", [a, b, c], [])) == 2
    monkeypatch.setattr(tjenester, "ollama", lambda konfig, tekster: [[1.0, 0.0]] * len(tekster))
    assert len(motor.velg(k, Lager(":memory:"), "t", [a, b, c], [])) == 1


def test_claude_bruker_abonnementet_og_faar_ingen_verktoy(k, monkeypatch):
    sett = {}

    def run(args, **kw):
        sett.update(args=args, **kw)
        return subprocess.CompletedProcess(args, 0, json.dumps({"result": "svar", "is_error": False, "usage": {"input_tokens": 5, "output_tokens": 2}}), "")

    monkeypatch.setenv("ANTHROPIC_API_KEY", "hemmelig")
    monkeypatch.setattr(tjenester.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(tjenester.subprocess, "run", run)
    m = {}
    assert tjenester.claude(k["claude"], "s", "æøå", m) == "svar" and m["tokens_inn"] == 5
    assert "ANTHROPIC_API_KEY" not in sett["env"] and sett["args"][sett["args"].index("--tools") + 1] == ""
    monkeypatch.setattr(tjenester.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 1, json.dumps({"result": "limit", "is_error": True}), ""))
    with pytest.raises(tjenester.Tjenestefeil, match="limit"):
        tjenester.claude(k["claude"], "s", "t", {})


def test_feil_viser_aldri_nokkelen(monkeypatch):
    def post(*a, **kw):
        raise requests.ConnectionError(str(kw["headers"]))

    monkeypatch.setenv("TAVILY_API_KEY", "tvly-hemmelig")
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(tjenester.Tjenestefeil) as e:
        tjenester.tavily("s", 1)
    assert "hemmelig" not in str(e.value)


@pytest.mark.parametrize("tekst", ['[{"a": 1}]', '```json\n[{"a": 1}]\n```', 'Her [er] svaret: [{"a": 1}]'])
def test_les_json(tekst):
    assert tjenester.les_json(tekst) == [{"a": 1}]


def test_gemini_bruker_reserven_naar_den_forste_er_opptatt(k, monkeypatch):
    adresser = []

    class Svar:
        def __init__(self, status):
            self.status_code, self.text = status, "opptatt"

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}]}

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(requests, "post", lambda url, **kw: adresser.append(url) or Svar(503 if len(adresser) == 1 else 200))
    assert tjenester.gemini(k["gemini"], "t", {}) == {"a": 1}
    assert k["gemini"]["modell"] in adresser[0] and k["gemini"]["chatmodeller"][1] in adresser[1]
