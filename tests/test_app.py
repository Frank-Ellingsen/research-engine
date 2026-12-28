"""Skjermen, uten nettleser og uten nett."""
from pathlib import Path

import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

from research import bakgrunn, tjenester
from research.motor import Stopp

ROT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_bytes((ROT / "config.toml").read_bytes())
    mappe = tmp_path / "local knowledge base"
    mappe.mkdir()
    (mappe / "lov.md").write_text("Kommunen skal betale avdrag. HEMMELIG", encoding="utf-8")
    monkeypatch.setattr(bakgrunn, "ROT", tmp_path)
    monkeypatch.setattr(tjenester, "ollama", lambda konfig, t: [[1.0, 0.5]] * len(t))
    monkeypatch.setattr(requests, "post", lambda *a, **kw: pytest.fail("Testen prøvde å gå på nett"))
    st.cache_resource.clear()
    bakgrunn.kunnskap(bakgrunn.konfig()).oppdater()
    return AppTest.from_file(str(ROT / "streamlit_app.py"), default_timeout=20)


def tekst(at):
    return " ".join(m.value for m in at.markdown)


def test_lokalt_svar_med_kilder(app, monkeypatch):
    monkeypatch.setattr(tjenester, "ollama_chat", lambda *a: iter(["Avdrag ", "[1]."]))
    at = app.run()
    at.segmented_control(key="modell").set_value("Lokal").run()
    at.chat_input[0].set_value("Hva med avdrag?").run()
    assert not at.exception and "Avdrag [1]." in tekst(at)
    assert any("lov.md" in t.value for t in at.text)
    assert any("kan blande sammen" in c.value for c in at.caption)


@pytest.mark.parametrize("hvem, funksjon", [("Gemini", "gemini_chat"), ("Claude", "claude")])
def test_skyen_faar_ingenting_for_brukeren_sier_ja(app, monkeypatch, hvem, funksjon):
    sendt = []
    monkeypatch.setattr(tjenester, funksjon, lambda k, system, t, m, **kw: sendt.append(t) or ["Svar [1]."][0 if hvem == "Claude" else slice(None)])
    at = app.run()
    at.segmented_control(key="modell").set_value(hvem).run()
    at.chat_input[0].set_value("Hva med avdrag?").run()
    assert sendt == [] and "HEMMELIG" in at.text_area[0].value
    at.button(key="avbryt").click().run()
    assert sendt == [] and not at.text_area
    at.chat_input[0].set_value("Hva med avdrag?").run()
    vist = at.text_area[0].value
    at.button(key="send").click().run()
    assert sendt == [vist] and "Svar [1]." in tekst(at) and not at.exception
    at.chat_input[0].set_value("Hva med avdrag igjen?").run()
    assert len(sendt) == 1 and at.text_area  # uten avkryssing spør appen hver gang


def test_ja_for_okten_gjelder_bare_den_tjenesten(app, monkeypatch):
    sendt = []
    monkeypatch.setattr(tjenester, "gemini_chat", lambda k, system, t, m: sendt.append(t) or iter(["Svar [1]."]))
    at = app.run()
    assert at.segmented_control(key="modell").value == "Gemini"
    at.chat_input[0].set_value("Hva med avdrag?").run()
    at.checkbox(key="husk").check().run()
    at.button(key="send").click().run()
    at.chat_input[0].set_value("Hva med avdrag igjen?").run()
    assert len(sendt) == 2 and not at.text_area
    at.segmented_control(key="modell").set_value("Claude").run()
    at.chat_input[0].set_value("Hva med avdrag da?").run()
    assert at.text_area and len(sendt) == 2


def test_feil_fra_modellen_vises(app, monkeypatch):
    def nede(*a):
        raise tjenester.Tjenestefeil("Ollama: fikk ikke kontakt")
        yield
    monkeypatch.setattr(tjenester, "ollama_chat", nede)
    at = app.run()
    at.segmented_control(key="modell").set_value("Lokal").run()
    at.chat_input[0].set_value("avdrag").run()
    assert not at.exception and "fikk ikke kontakt" in tekst(at)


def test_rapport_lages_og_lagres_i_kunnskapsbasen(app, tmp_path, monkeypatch):
    def kjor(k, lager, tema, leverandor, ut):
        ut.mkdir()
        (ut / "r.md").write_text(f"# {tema}", encoding="utf-8")
        return ut / "r.md", []

    startet = []
    monkeypatch.setattr(bakgrunn.motor, "kjor", kjor)
    monkeypatch.setattr(bakgrunn, "start_oppdatering", lambda: startet.append(1))
    at = app.run().switch_page("app_pages/rapport.py").run()
    at.text_input(key="tema").set_value("DuckDB")
    at.button(key="lag").click().run()
    at.run()
    assert "# DuckDB" in tekst(at)
    at.button(key="lagre").click().run()
    assert (tmp_path / "local knowledge base" / "research" / "r.md").exists() and startet == [1]
    assert at.success and not at.exception


def test_stoppet_rapport_viser_hvorfor(app, monkeypatch):
    def kjor(*a):
        raise Stopp("For lite grunnlag")
    monkeypatch.setattr(bakgrunn.motor, "kjor", kjor)
    at = app.run().switch_page("app_pages/rapport.py").run()
    at.text_input(key="tema").set_value("x")
    at.button(key="lag").click().run()
    at.run()
    assert at.error[0].value == "For lite grunnlag" and not at.exception


def test_kunnskapsbasen_viser_status(app, tmp_path):
    (tmp_path / "local knowledge base" / "feil.pdf").write_bytes(b"x")
    bakgrunn.kunnskap(bakgrunn.konfig()).oppdater()
    at = app.run().switch_page("app_pages/kunnskapsbase.py").run()
    assert not at.exception and [m.value for m in at.metric] == ["1", "1", "1"]
