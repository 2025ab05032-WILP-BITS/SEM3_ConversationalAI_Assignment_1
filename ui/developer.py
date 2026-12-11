"""Demo tools and evidence in the Developer workspace."""

import streamlit as st

from ui.backend import CustomerSession, DEMO_ACCOUNT, runtime_root
from ui.bill_review import show as show_bill_review
from ui.chat import show as show_chat_tools
from ui.evidence import show as show_evidence
from ui.my_service import show as show_my_service


def show() -> None:
    """Open the selected developer view and initialize a demo customer session when needed."""
    database = st.session_state["demo_database"]
    if "customer_session" not in st.session_state:
        accounts = st.session_state["demo_accounts"]
        account = DEMO_ACCOUNT if DEMO_ACCOUNT in accounts else accounts[0]
        st.session_state["customer_session"] = CustomerSession(database, runtime_root() / "audit", account)

    session = st.session_state["customer_session"]
    st.caption(f"Synthetic account {session.account} · {session.day:%d %b %Y}"
               + (" · Isolated database" if session.database != database else ""))
    views = {
        "Chat tools": show_chat_tools,
        "Bill Review": show_bill_review,
        "My Service": show_my_service,
        "Demo & Evidence": show_evidence,
    }
    section = st.radio("Developer tools", views.keys(), horizontal=True)
    views[section]()


if __name__ == "__main__":
    show()
