"""Cookie exchange blind-voting app.

Run locally:   streamlit run app.py
Pages:
  /        guest voting (what the QR code opens)
  /admin   Gabe's control panel (password protected)
  /live    full-screen results for the TV
"""

import streamlit as st

import db
from views import admin, guest, live

st.set_page_config(page_title="Cookie Vote", page_icon=":material/cookie:", layout="centered")

db.engine()  # create tables and defaults on first run

pg = st.navigation(
    [
        st.Page(guest.render, title="Vote", icon=":material/how_to_vote:", url_path="vote", default=True),
        st.Page(admin.render, title="Admin", icon=":material/settings:", url_path="admin"),
        st.Page(live.render, title="Live results", icon=":material/tv:", url_path="live"),
    ],
    position="hidden",  # guests only ever see the voting page
)
pg.run()
