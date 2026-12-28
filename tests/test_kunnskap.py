"""Indeks og søk. Embedding er erstattet av en ordteller, så testene går aldri på nett."""
import tomllib
from pathlib import Path

import pytest

from research import tjenester
from research.kunnskap import Kunnskap, Opptatt
from research.motor import Stopp
from tests.test_dokumenter import lag_pdf

ORD = ["avdrag", "ferie", "anskaffelse", "selvkost"]


@pytest.fixture
def embedding(monkeypatch):
    kall = []

    def ollama(konfig, tekster):
        kall.extend(tekster)
        return [[float(t.lower().count(o)) for o in ORD] + [0.01] for t in tekster]

    monkeypatch.setattr(tjenester, "ollama", ollama)
    return kall


@pytest.fixture
def kb(tmp_path, embedding):
    mappe = tmp_path / "kb"
    mappe.mkdir()
    (mappe / "loven.md").write_text("Kommunen skal betale avdrag på lån etter § 14-18.", encoding="utf-8")
    lag_pdf(mappe / "ferie.pdf", ["Forside", "Rett til ferie"])
    k = tomllib.loads((Path(__file__).resolve().parents[1] / "config.toml").read_text(encoding="utf-8"))
    return Kunnskap(tmp_path / "data" / "kunnskap.db", mappe, k)


def test_finner_riktig_fil_og_side(kb):
    assert kb.oppdater()["nye"] == 2
    t = kb.sok("ferie", 1)[0]
    assert (t.fil, t.side, t.ai) == ("ferie.pdf", 2, False)


def test_behandler_bare_endringer(kb, embedding):
    kb.oppdater()
    embedding.clear()
    assert kb.oppdater() == {"nye": 0, "endret": 0, "slettet": 0, "ulesbare": 0} and embedding == []
    (kb.mappe / "loven.md").write_text("Nå handler den om selvkost i stedet.", encoding="utf-8")
    (kb.mappe / "ferie.pdf").unlink()
    r = kb.oppdater()
    assert (r["endret"], r["slettet"]) == (1, 1) and len(embedding) == 1
    assert {t.fil for t in kb.sok("avdrag ferie selvkost", 9)} == {"loven.md"}
    assert not any("avdrag" in t.tekst for t in kb.sok("avdrag", 9))


def test_ulesbar_fil_fores_opp_og_resten_fortsetter(kb):
    (kb.mappe / "a-odelagt.pdf").write_bytes(b"x")
    lag_pdf(kb.mappe / "b-skannet.pdf", ["", ""])
    assert kb.oppdater()["ulesbare"] == 2
    assert {f for f, _ in kb.status()["ulesbare"]} == {"a-odelagt.pdf", "b-skannet.pdf"}
    assert kb.sok("avdrag", 1)[0].fil == "loven.md"
    assert kb.oppdater()["ulesbare"] == 0  # leses ikke på nytt når filen er uendret


def test_nokkelord_virker_uten_ollama_og_neste_kjoring_fortsetter(kb, embedding, monkeypatch):
    virker = tjenester.ollama

    def nede(*a):
        raise tjenester.Tjenestefeil("nede")

    monkeypatch.setattr(tjenester, "ollama", nede)
    with pytest.raises(tjenester.Tjenestefeil):
        kb.oppdater()
    assert kb.sok("minst avdraget avdrag", 1)[0].fil == "loven.md"
    s = kb.status()
    assert s["biter"] == 3 and s["vektorer"] == 0
    monkeypatch.setattr(tjenester, "ollama", virker)
    kb.oppdater()
    assert kb.status()["vektorer"] == 3


@pytest.mark.parametrize("sporsmal", ['§ 14-18', '"', 'avdrag AND (NOT', "a* OR ^b", "lån: hva?"])
def test_spesialtegn_i_sporsmal(kb, sporsmal):
    kb.oppdater()
    kb.sok(sporsmal, 3)


def test_paragraf_og_boyning_treffer_paa_nokkelord(kb):
    kb.oppdater()
    assert kb._nokkelord("§ 14-18") and kb._nokkelord("betal")


def test_tomt_sporsmal_og_tom_indeks_gir_ingen_treff(kb):
    assert kb.sok("avdrag", 3) == []
    kb.oppdater()
    assert kb.sok("  ", 3) == []


def test_soket_venter_ikke_paa_ollama_mens_indeksen_bygges(kb, embedding):
    kb.oppdater()
    embedding.clear()
    with kb.laas():
        assert kb.sok("avdrag", 1)[0].fil == "loven.md"
    assert embedding == []


def test_like_biter_gir_ett_treff(kb):
    (kb.mappe / "loven (1).md").write_bytes((kb.mappe / "loven.md").read_bytes())
    kb.oppdater()
    assert len([t for t in kb.sok("avdrag", 9) if "avdrag" in t.tekst]) == 1


def test_rapport_merkes_som_ai_og_overskriver_aldri(kb, tmp_path):
    for i, tekst in enumerate(("Rapport om selvkost", "En annen om selvkost")):
        (tmp_path / str(i)).mkdir()
        (tmp_path / str(i) / "r.md").write_text(tekst, encoding="utf-8")
    a, b = kb.lagre_rapport(tmp_path / "0" / "r.md"), kb.lagre_rapport(tmp_path / "1" / "r.md")
    assert a != b and kb.lagre_rapport(tmp_path / "0" / "r.md") == a
    kb.oppdater()
    assert all(t.ai for t in kb.sok("selvkost", 2))


def test_manglende_mappe_sletter_ikke_indeksen(kb):
    kb.oppdater()
    kb.mappe.rename(kb.mappe.with_name("flyttet"))
    with pytest.raises(Stopp):
        kb.oppdater()
    assert kb.status()["biter"] == 3


def test_bare_en_oppdatering_om_gangen(kb):
    with kb.laas():
        assert kb.kjorer()
        with pytest.raises(Opptatt):
            kb.oppdater()
    assert not kb.kjorer()


def test_fil_lagt_til_underveis_blir_med(kb, monkeypatch):
    ekte, lagt_til = tjenester.ollama, []

    def ollama(konfig, tekster):
        if not lagt_til:
            lagt_til.append(1)
            (kb.mappe / "ny.md").write_text("anskaffelse", encoding="utf-8")
        return ekte(konfig, tekster)

    monkeypatch.setattr(tjenester, "ollama", ollama)
    assert kb.oppdater()["nye"] == 3


def test_paragrafnummer_soker_paa_hele_nummeret(kb):
    (kb.mappe / "annen.md").write_text("§ 14-1 og § 3-18 handler om 14, 5 og 18.", encoding="utf-8")
    kb.oppdater()
    filer = [kb.con.execute("SELECT f.sti FROM bit b JOIN fil f ON f.id = b.fil WHERE b.id = ?", (n,)).fetchone()[0] for n in kb._nokkelord("§ 14-18")]
    assert filer == ["loven.md"]
