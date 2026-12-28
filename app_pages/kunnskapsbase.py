"""Status for indeksen, og oppdatering av den."""
import streamlit as st

from research import bakgrunn

k = bakgrunn.konfig()
kb = bakgrunn.kunnskap(k)
st.title("Kunnskapsbase")
st.caption(f"Leser PDF, DOCX, MD og TXT fra {kb.mappe}. Bare nye, endrede og slettede filer behandles.")

if st.button("Oppdater", type="primary", icon=":material/sync:", key="oppdater", disabled=kb.kjorer()):
    bakgrunn.start_oppdatering()
    st.session_state.startet = 5  # prosessen bruker noen sekunder på å ta låsen


@st.fragment(run_every=3)
def status():
    kb = bakgrunn.kunnskap(k)
    v, venter, kjorer = kb.status(), st.session_state.get("startet", 0), kb.kjorer()
    st.session_state.startet = 0 if kjorer else max(venter - 1, 0)
    if kjorer != st.session_state.get("kjorte", kjorer):
        st.session_state.kjorte = kjorer
        st.rerun()
    st.session_state.kjorte = kjorer
    with st.container(horizontal=True):
        st.metric("Filer", v["filer"])
        st.metric("Tekstbiter", v["biter"])
        st.metric("Uten lesbar tekst", len(v["ulesbare"]))
    if v["biter"]:
        st.progress(v["vektorer"] / v["biter"], text=f"{v['vektorer']} av {v['biter']} biter har vektor")
    if kjorer or venter:
        st.info("Oppdateringen kjører. Den fortsetter om du lukker appen, og chatten kan brukes så lenge, men svarer tregere.")
    elif bakgrunn.loggfil().exists():
        siste = bakgrunn.loggfil().read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1:]
        if siste and siste[0].startswith("Stoppet"):
            st.error(siste[0], title="Forrige oppdatering stoppet")
        elif v["vektorer"] < v["biter"]:
            st.warning("Oppdateringen er ikke fullført. Velg Oppdater for å fortsette der den slapp.")
    if v["ulesbare"]:
        with st.expander("Filer uten lesbar tekst"):
            st.table([{"Fil": f, "Årsak": g} for f, g in v["ulesbare"]])


status()
