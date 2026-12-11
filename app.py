"""Streamlit entry point for the ServiceMate V34 demonstration."""

import sqlite3

import streamlit as st

from service_mate.billing_import import BillingImportError
from ui.backend import demo_accounts, import_snapshot, runtime_root


st.set_page_config(page_title="ServiceMate", page_icon="⚡", layout="wide",
                   initial_sidebar_state="expanded")


@st.cache_resource(show_spinner="Preparing the November 2026 demo data…")
def prepare_workspace(root):
    """Initialise the demo database and load synthetic accounts into the Streamlit cache."""
    database = root / "billing.sqlite"
    import_snapshot(database)
    return database, demo_accounts(database)


try:
    database, accounts = prepare_workspace(runtime_root())
except (BillingImportError, OSError, sqlite3.Error, ValueError):
    st.error("The demo database could not be opened. Check the billing files and runtime directory.")
    st.stop()

st.session_state["demo_database"] = database
st.session_state["demo_accounts"] = accounts

page = st.navigation([
    st.Page("ui/user.py", title="User", icon=":material/chat:", default=True),
    st.Page("ui/developer.py", title="Developer", icon=":material/code:"),
])
page.run()
