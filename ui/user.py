"""Customer chat with a synthetic account picker."""

import sqlite3

import streamlit as st

from service_mate.db import DatabaseError
from ui.backend import CustomerSession, DEMO_ACCOUNT, UserConversation, runtime_root
from ui.my_service import show_requests


def show() -> None:
    """Set up the customer view and display its chat and service requests."""
    st.set_page_config(layout="centered")
    database = st.session_state["demo_database"]
    accounts = st.session_state["demo_accounts"]
    conversation = st.session_state.get("user_conversation")
    selected = conversation.service.account if conversation is not None else DEMO_ACCOUNT
    account = st.sidebar.selectbox(
        "Account", accounts, index=accounts.index(selected) if selected in accounts else 0,
        key="user_account",
    )

    if conversation is None or conversation.service.account != account or conversation.service.database != database:
        conversation = UserConversation(CustomerSession(database, runtime_root() / "audit", account))
        st.session_state["user_conversation"] = conversation

    enabled = st.sidebar.toggle("Simulate V34 backend failures", value=conversation.service.failure_rate > 0)
    conversation.service.set_failure_simulation(enabled)
    st.sidebar.caption(f"Backend failures {conversation.service.failure_rate:.0%} · seed {conversation.service.failure_seed}")
    st.title("ServiceMate")
    try:
        account_view = conversation.service.account_view()
        conversation.synchronize_transcript()
    except (DatabaseError, OSError, sqlite3.Error):
        st.error("I can’t open this account right now. Please try again.")
        return

    chat, my_service = st.tabs(["Chat", "My Service"])
    with chat:
        _chat(conversation, account_view)
    with my_service:
        st.subheader("Service Requests")
        show_requests(account_view.requests)


def _chat(conversation, account_view) -> None:
    """Render the customer transcript and the controls for chatting or answering a pending confirmation."""
    def send(text: str) -> None:
        """Submit a customer message with the active approval target and refresh the view."""
        conversation.turn(text, approval=account_view.approval_target)
        st.rerun()

    if not conversation.messages:
        with st.chat_message("assistant", avatar=":material/bolt:"):
            reading = account_view.reading
            if reading is None:
                st.markdown("How can I help? You can check a bill, report a billing issue, "
                            "check a power outage, or submit a meter reading.")
            else:
                action = ("Say **continue** to resume it." if reading["state"] == "APPROVED"
                          else "Should I submit it?")
                st.markdown(f"You have a pending reading of **{reading['value_kwh']:,} kWh** "
                            f"for **{reading['reading_date']}**. {action}")

    for text, reply in conversation.messages:
        with st.chat_message("user"):
            st.text(text)
        with st.chat_message("assistant", avatar=":material/bolt:"):
            st.markdown(reply)

    draft = conversation.review.draft
    if draft is not None and draft.ready and account_view.approval_target is None:
        with st.container(border=True):
            st.subheader("Review your request")
            st.caption(f"Billing period {draft.bill.period}")
            st.text(draft.summary)
            confirm, edit, cancel = st.columns(3)
            if confirm.button("Submit request", type="primary", width="stretch"):
                send("yes")
            if edit.button("Edit details", width="stretch"):
                send("Edit")
            if cancel.button("Cancel request", width="stretch"):
                send("Cancel")

    prompt = st.chat_input("Message ServiceMate", max_chars=1200, key=f"user_message_{conversation.service.session_id}")
    if prompt:
        send(prompt)


if __name__ == "__main__":
    show()
