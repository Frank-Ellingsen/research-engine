"""Spørsmål til dokumentene. Ingenting sendes til Claude før brukeren har sett teksten og sagt ja."""
import streamlit as st

from research import bakgrunn, chat
from research.tjenester import Tjenestefeil

k = bakgrunn.konfig()
kb = bakgrunn.kunnskap(k)
s = st.session_state
s.setdefault("samtale", [])
s.setdefault("venter", None)
LOKAL, CLAUDE = "Lokal modell", "Claude"
FORBEHOLD = "Svar fra en liten lokal modell. Den kan blande sammen vilkår og unntak, så kontroller mot kildene under."


def vis_kilder(treff, merknader=()):
    for m in merknader:
        st.warning(m)
    with st.expander(f"Kilder ({len(treff)})", icon=":material/description:"):
        for i, t in enumerate(treff, 1):
            st.markdown(f"**[{i}]**")
            st.text(chat.navn(t))
            st.caption("Rapport skrevet av en språkmodell" if t.ai else "Dokument")
            st.text(t.tekst)


def svart(svar, treff, lokal=False):
    s.samtale.append({"rolle": "assistant", "tekst": svar, "treff": treff, "lokal": lokal, "merknader": chat.merknader(svar, treff) if treff else []})


def avbryt():
    s.venter = None
    s.samtale.pop()


st.title("Spør dokumentene")
with st.container(horizontal=True, vertical_alignment="bottom"):
    modell = st.segmented_control("Hvem svarer?", [LOKAL, CLAUDE], default=LOKAL, required=True, key="modell", disabled=bool(s.venter))
    if st.button("Ny samtale", icon=":material/edit_square:", key="ny"):
        s.samtale, s.venter = [], None
        st.rerun()
st.caption("Lokal: alt blir på maskinen, og svaret tar et minutt eller to. Bruk den til å finne riktig sted i dokumentene. Claude: bedre til å tolke regler, men du må godkjenne utdragene som sendes.")

status = kb.status()
if not status["biter"]:
    st.info("Kunnskapsbasen er tom. Åpne siden Kunnskapsbase og velg Oppdater.")
elif status["vektorer"] < status["biter"]:
    st.info(f"Indeksen er ikke ferdig ({status['vektorer']} av {status['biter']} biter har vektor). Søket bruker mest nøkkelord så lenge.")

for m in s.samtale:
    with st.chat_message(m["rolle"]):
        st.markdown(m["tekst"])
        if m.get("lokal"):
            st.caption(FORBEHOLD)
        if m.get("treff"):
            vis_kilder(m["treff"], m["merknader"])

sporsmal = st.chat_input("Still et spørsmål til dokumentene", key="sporsmal", submit_mode="disable", disabled=bool(s.venter) or not status["biter"])
if sporsmal and sporsmal.strip():
    historikk = [(m["rolle"], m["tekst"]) for m in s.samtale]
    s.samtale.append({"rolle": "user", "tekst": sporsmal})
    with st.chat_message("user"):
        st.markdown(sporsmal)
    with st.chat_message("assistant"):
        with st.spinner("Søker i dokumentene"):
            treff = kb.sok(chat.soketekst(sporsmal, historikk), k["kunnskap"]["treff_claude" if modell == CLAUDE else "treff_lokal"])
        if not treff:
            svart(chat.IKKE_FUNNET, [])
            st.rerun()
        system, tekst = chat.ledetekst(sporsmal, treff, historikk)
        if modell == CLAUDE:
            s.venter = {"system": system, "tekst": tekst, "treff": treff}
            st.rerun()
        try:
            svarfelt = st.container()
            vis_kilder(treff)  # vises med en gang: søket er raskt, og modellen er treg
            with svarfelt, st.spinner("Leser utdragene og skriver. Kildene kan leses så lenge"):
                svar = st.write_stream(chat.svar_lokalt(k, bakgrunn.lager(), system, tekst))
            svart(svar or "Modellen ga ikke noe svar. Prøv igjen.", treff, lokal=True)
        except Tjenestefeil as e:
            svart(f"Fikk ikke svar. {e}", [])
    st.rerun()

if s.venter:
    with st.container(border=True):
        st.subheader("Sende dette til Claude?")
        st.caption(f"{len(s.venter['treff'])} utdrag fra egne filer, sammen med spørsmålet og det siste av samtalen. Bruker av Pro-kvoten.")
        st.text_area("Teksten som sendes", s.venter["tekst"], height=300, disabled=True)
        with st.container(horizontal=True):
            ja = st.button("Send til Claude", type="primary", key="send")
            st.button("Avbryt", key="avbryt", on_click=avbryt)
        if ja:
            v, s.venter = s.venter, None  # tømmes først, så et nytt klikk ikke sender to ganger
            try:
                with st.spinner("Claude svarer"):
                    svart(chat.svar_claude(k, bakgrunn.lager(), v["system"], v["tekst"]), v["treff"])
            except Tjenestefeil as e:
                svart(f"Fikk ikke svar. {e}", [])
            st.rerun()
