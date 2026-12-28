"""Spørsmål til dokumentene. Ingenting sendes til Gemini eller Claude før brukeren har sett teksten og sagt ja."""
import streamlit as st

from research import bakgrunn, chat
from research.tjenester import Tjenestefeil

k = bakgrunn.konfig()
kb = bakgrunn.kunnskap(k)
s = st.session_state
s.setdefault("samtale", [])
s.setdefault("venter", None)
s.setdefault("samtykke", set())  # tjenester brukeren har sagt ja til for resten av økten
OM = {
    chat.GEMINI: "Raskest, vanligvis noen sekunder. Google kan bruke det som sendes på gratisnivået til å forbedre tjenestene sine.",
    chat.CLAUDE: "Rundt fem sekunder. Bruker av Pro-kvoten.",
    chat.LOKAL: "Alt blir på maskinen, men svaret tar et minutt eller to. Modellen er liten og kan blande sammen vilkår og unntak.",
}


def vis_kilder(treff, merknader=()):
    for m in merknader:
        st.warning(m)
    with st.expander(f"Kilder ({len(treff)})", icon=":material/description:"):
        for i, t in enumerate(treff, 1):
            st.markdown(f"**[{i}]**")
            st.text(chat.navn(t))
            st.text(t.tekst)


def lagre(svar, treff, hvem=""):
    s.samtale.append({"rolle": "assistant", "tekst": svar, "treff": treff, "hvem": hvem, "merknader": chat.merknader(svar, treff) if treff else []})


def svar_naa(hvem, system, tekst, treff):
    with st.chat_message("assistant"):
        svarfelt = st.container()
        vis_kilder(treff)  # vises med en gang, så de kan leses mens modellen skriver
        try:
            with svarfelt, st.spinner(f"{hvem} svarer"):
                svar = st.write_stream(chat.svar(k, bakgrunn.lager(), hvem, system, tekst))
            lagre(svar or "Modellen ga ikke noe svar. Prøv igjen.", treff, hvem)
        except Tjenestefeil as e:
            lagre(f"Fikk ikke svar. {e}", [])
    st.rerun()


def avbryt():
    s.venter = None
    s.samtale.pop()


st.title("Spør dokumentene")
with st.container(horizontal=True, vertical_alignment="bottom"):
    hvem = st.segmented_control("Hvem svarer?", list(OM), default=chat.GEMINI, required=True, key="modell", disabled=bool(s.venter))
    if st.button("Ny samtale", icon=":material/edit_square:", key="ny"):
        s.samtale, s.venter = [], None
        st.rerun()
st.caption(OM[hvem])

status = kb.status()
if not status["biter"]:
    st.info("Kunnskapsbasen er tom. Åpne siden Kunnskapsbase og velg Oppdater.")
elif status["vektorer"] < status["biter"]:
    st.info(f"Indeksen er ikke ferdig ({status['vektorer']} av {status['biter']} biter har vektor). Søket bruker mest nøkkelord så lenge.")

for m in s.samtale:
    with st.chat_message(m["rolle"]):
        st.markdown(m["tekst"])
        if m.get("hvem"):
            st.caption(f"Svar fra {m['hvem']}." if m["hvem"] != chat.LOKAL else "Svar fra en liten lokal modell. Den kan blande sammen vilkår, så kontroller mot kildene.")
        if m.get("treff"):
            vis_kilder(m["treff"], m["merknader"])

sporsmal = st.chat_input("Still et spørsmål til dokumentene", key="sporsmal", submit_mode="disable", disabled=bool(s.venter) or not status["biter"])
if sporsmal and sporsmal.strip():
    historikk = [(m["rolle"], m["tekst"]) for m in s.samtale]
    s.samtale.append({"rolle": "user", "tekst": sporsmal})
    with st.chat_message("user"):
        st.markdown(sporsmal)
    treff = kb.sok(chat.soketekst(sporsmal, historikk), k["kunnskap"]["treff_lokal" if hvem == chat.LOKAL else "treff_sky"])
    if not treff:
        lagre(chat.IKKE_FUNNET, [])
        st.rerun()
    system, tekst = chat.ledetekst(sporsmal, treff, historikk)
    if hvem == chat.LOKAL or hvem in s.samtykke:
        svar_naa(hvem, system, tekst, treff)
    s.venter = {"hvem": hvem, "system": system, "tekst": tekst, "treff": treff}
    st.rerun()

if s.venter:
    v = s.venter
    with st.container(border=True):
        st.subheader(f"Sende dette til {v['hvem']}?")
        st.caption(f"{len(v['treff'])} utdrag fra egne filer, sammen med spørsmålet og det siste av samtalen. {OM[v['hvem']]}")
        st.text_area("Teksten som sendes", v["tekst"], height=300, disabled=True)
        husk = st.checkbox(f"Ikke spør igjen for {v['hvem']} før appen lastes på nytt", key="husk")
        with st.container(horizontal=True):
            ja = st.button(f"Send til {v['hvem']}", type="primary", key="send")
            st.button("Avbryt", key="avbryt", on_click=avbryt)
    if ja:
        s.venter = None  # tømmes først, så et nytt klikk ikke sender to ganger
        if husk:
            s.samtykke.add(v["hvem"])
        svar_naa(v["hvem"], v["system"], v["tekst"], v["treff"])
