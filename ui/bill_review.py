"""Bill review chat and saved requests for the active demo account."""

import sqlite3

import streamlit as st

from ui.backend import CustomerSession
from ui.my_service import show_requests


EXAMPLE = "My November bill looks wrong. You missed 42 units."


def show() -> None:
    """Render the bill review screen and keep its conversation scoped to the active customer session."""
    session = st.session_state["customer_session"]
    if st.session_state.get("bill_review_scope") != session.session_id:
        st.session_state["bill_review_scope"] = session.session_id
        st.session_state["bill_review_conversation"] = CustomerSession(
            session.database, session.log_dir, session.account, session.day, settings=session.settings,
            failure_rate=session.failure_rate, failure_seed=session.failure_seed,
        )
        st.session_state["bill_review_transcript"] = []

    conversation = st.session_state["bill_review_conversation"]
    transcript = st.session_state["bill_review_transcript"]

    def send(text: str) -> None:
        """Send a request to the review session, append its reply, and refresh the chat."""
        try:
            reply = conversation.turn(text).text
        except OSError:
            reply = "The review service is temporarily unavailable. Check your request status before submitting again."
        transcript.append((text, reply))
        st.rerun()

    st.title("Bill Review")
    st.caption(f"Account {session.account} · Demo reviews are saved locally")
    chat, requests = st.columns((2, 1), gap="large")
    with requests:
        st.subheader("Saved requests")
        try:
            recent = conversation.account_view().requests
        except sqlite3.Error:
            recent = []
            st.warning("Saved requests are temporarily unavailable.")
        else:
            if not recent:
                st.caption("Filed reviews will appear here.")
        if recent:
            show_requests(recent)
        if st.button("Check latest request", width="stretch"):
            send("Any update on my latest request?")

    with chat:
        if not transcript:
            st.write("Tell me what looks wrong on your bill, or ask for an update on a review request.")
            if st.button("Try the November bill example"):
                send(EXAMPLE)

        for text, reply in transcript:
            with st.chat_message("user"):
                st.text(text)
            with st.chat_message("assistant", avatar=":material/bolt:"):
                st.markdown(reply)

        draft = conversation.reviews.draft
        if draft is not None and draft.ready:
            approve, cancel = st.columns(2)
            if approve.button("Submit review", type="primary", width="stretch"):
                send("yes")
            if cancel.button("Cancel", width="stretch"):
                send("Cancel")
        elif draft is not None and draft.amount is not None:
            missing, reading = st.columns(2)
            if missing.button("Amount missing", width="stretch"):
                send("It’s the amount missing.")
            if reading.button("Meter reading", width="stretch"):
                send("It’s the reading shown on my meter.")

        text = st.chat_input("Describe a bill issue or ask for a status", max_chars=1200, key="bill_review_input")
        if text:
            send(text)


if __name__ == "__main__":
    show()
