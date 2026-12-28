"""Start: python -m streamlit run streamlit_app.py"""
import streamlit as st

st.set_page_config(page_title="Research Engine", page_icon=":material/library_books:")
st.navigation([
    st.Page("app_pages/chat.py", title="Chat", icon=":material/forum:", default=True),
    st.Page("app_pages/rapport.py", title="Research", icon=":material/travel_explore:"),
    st.Page("app_pages/kunnskapsbase.py", title="Kunnskapsbase", icon=":material/library_books:"),
], position="top").run()
