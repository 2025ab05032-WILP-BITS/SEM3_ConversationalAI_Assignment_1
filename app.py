"""Streamlit entry point for the ServiceMate V34 demonstration."""

import sqlite3

import streamlit as st

from service_mate.billing_import import BillingImportError
from ui.backend import CustomerSession, DEMO_ACCOUNT, demo_accounts, import_snapshot, runtime_root


st.set_page_config(page_title="ServiceMate", page_icon="⚡", layout="wide",
                   initial_sidebar_state="expanded")


@st.cache_resource(show_spinner="Preparing the November 2026 demo data…")
def prepare_workspace(root):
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
if "customer_session" not in st.session_state:
    account = DEMO_ACCOUNT if DEMO_ACCOUNT in accounts else accounts[0]
    st.session_state["customer_session"] = CustomerSession(database, runtime_root() / "audit", account)

session = st.session_state["customer_session"]
with st.sidebar:
    st.header("ServiceMate")
    st.caption("Electricity customer service • V34")
    st.divider()
    st.markdown("**Synthetic demo account**")
    st.text(session.account)
    st.caption(f"Session date · {session.day:%d %b %Y}")
    if session.database != database:
        st.caption("Isolated scenario database")

page = st.navigation([
    st.Page("ui/chat.py", title="Chat", icon=":material/chat:", default=True),
    st.Page("ui/bill_review.py", title="Bill Review", icon=":material/rate_review:"),
    st.Page("ui/my_service.py", title="My Service", icon=":material/receipt_long:"),
    st.Page("ui/evidence.py", title="Demo & Evidence", icon=":material/fact_check:"),
])
page.run()
