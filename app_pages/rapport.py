"""Lag en rapport, les den og lagre den i kunnskapsbasen."""
import os

import streamlit as st

from research import bakgrunn

k = bakgrunn.konfig()


@st.cache_resource
def jobb() -> bakgrunn.Rapportjobb:
    return bakgrunn.Rapportjobb()


j = jobb()
st.title("Lag en researchrapport")
if not os.environ.get("TAVILY_API_KEY") and k["sok"]["leverandor"] != "tavily":
    st.warning("TAVILY_API_KEY er ikke satt. Claude Code søker i stedet, så rapporten bruker fire kall av Pro-kvoten i stedet for ett.")
with st.form("ny_rapport"):
    tema = st.text_input("Tema", placeholder="DuckDB mot SQLite for lokal analyse", max_chars=200, key="tema")
    st.caption("Temaet sendes til Gemini, søketjenesten og Claude. Bruk bare offentlige temaer. Dokumentene i kunnskapsbasen sendes ikke.")
    if st.form_submit_button("Lag rapport", type="primary", key="lag", disabled=j.kjorer):
        if tema.strip():
            j.start(k, tema.strip())
            st.session_state.pop("valgt", None)
        else:
            st.error("Skriv et tema først.")


@st.fragment(run_every=2 if j.kjorer else None)
def framdrift():
    if j.kjorer:
        with st.status(f"Lager rapport om {j.tema}. Det tar noen minutter, og du kan bytte side.", expanded=True):
            for linje in list(j.linjer):
                st.text(linje)
        st.session_state.fulgte = True
    elif st.session_state.pop("fulgte", False):
        st.rerun()


framdrift()
if j.feil:
    st.error(j.feil, title="Rapporten ble ikke laget")

rapporter = sorted((bakgrunn.ROT / "rapporter").glob("*.md"), reverse=True)
if rapporter:
    st.header("Rapporter")
    fil = st.selectbox("Velg rapport", rapporter, format_func=lambda f: f.stem, key="valgt")
    tekst = fil.read_text(encoding="utf-8")
    with st.container(horizontal=True):
        if st.button("Lagre i kunnskapsbasen", type="primary", icon=":material/library_add:", key="lagre"):
            kb = bakgrunn.kunnskap(k)
            maal = kb.lagre_rapport(fil)
            if not kb.kjorer():  # en oppdatering som allerede kjører, finner filen selv
                bakgrunn.start_oppdatering()
            st.session_state.lagret = maal.relative_to(kb.mappe).as_posix()
        st.download_button("Last ned", tekst, file_name=fil.name, mime="text/markdown", icon=":material/download:", key="last_ned")
    if navn := st.session_state.pop("lagret", None):
        st.success(f"Lagret som {navn}. Den blir søkbar i chatten når indeksen er oppdatert.")
    with st.container(border=True):
        st.markdown(tekst)
