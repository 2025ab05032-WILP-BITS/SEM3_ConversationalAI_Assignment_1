"""Service activity, receipts, and memory controls."""

import streamlit as st

from ui.chat import AREAS, PREFERENCES, approval_panel, render_reply, send


def show_requests(requests) -> None:
    if not requests:
        st.info("Submitted bill requests will appear here.")
    for request in requests:
        status = request.status.replace("_", " ").title()
        with st.expander(f"{request.reference} · {request.title} · {status}"):
            st.write(f"Billing period {request.bill_period}")
            if request.missing_kwh is not None:
                st.write(f"Missing usage {request.missing_kwh:,} kWh")
            if request.details:
                st.text(request.details)
            st.caption(f"Filed {request.filed_on}")


def show() -> None:
    session = st.session_state["customer_session"]
    account = session.account_view()
    st.title("My Service")
    st.caption(f"Account {session.account} · Meter {account.meter_id}")
    preferences, receipts, history, requests = st.tabs([
        "Saved preferences", "Reading receipts", "This session", "Service Requests",
    ])

    with requests:
        show_requests(account.requests)

    with preferences:
        if account.preferences:
            for key, value in account.preferences.items():
                st.write(f"**{PREFERENCES[key]}** · {value.title()}")
        else:
            st.info("ServiceMate has no saved preferences for this account.")

        approval_panel(session, account, prefix="my_service")
        if account.approval_target is None:
            with st.form("update_preference"):
                area, style = st.columns(2)
                preferred_area = area.selectbox("Preferred outage area", ["Keep current", *AREAS])
                reply_style = style.selectbox("Reply style", ["Keep current", "Brief", "Detailed"])
                if st.form_submit_button("Review preference", type="primary"):
                    if preferred_area != "Keep current" and reply_style != "Keep current":
                        st.warning("Choose one preference at a time so you can approve each change.")
                    elif preferred_area != "Keep current":
                        send(session, f"Remember {preferred_area} as my preferred outage area.")
                        st.rerun()
                    elif reply_style != "Keep current":
                        send(session, f"Remember my {reply_style.lower()} reply style.")
                        st.rerun()
                    else:
                        st.info("Select a preference to review.")
            if account.preferences:
                with st.form("forget_preference"):
                    choices = [*account.preferences, "all"]
                    key = st.selectbox("Preference to forget", choices,
                                       format_func=lambda value: PREFERENCES.get(value, "All preferences"))
                    confirm = st.checkbox("Confirm deletion of the selected preference")
                    if st.form_submit_button("Forget preference"):
                        if not confirm:
                            st.warning("Confirm the deletion to continue.")
                        else:
                            send(session, {
                                "all": "forget all preferences",
                                "preferred_area": "forget preferred area",
                                "reply_style": "forget reply style",
                            }[key])
                            st.rerun()

    with receipts:
        if account.receipts:
            for row in account.receipts:
                with st.expander(f"{row['reading_date']} · {row['value_kwh']:,} kWh"):
                    st.write(f"Meter {row['meter_id']}")
                    st.code(row["operation_id"], language=None)
        else:
            st.info("No meter reading receipts for this account.")
        with st.form("verify_receipt"):
            reference = st.text_input("Receipt reference", max_chars=32)
            if st.form_submit_button("Verify receipt", disabled=account.approval_target is not None):
                if reference.strip():
                    render_reply(send(session, f"Find receipt {reference.strip()}"))
                else:
                    st.error("Enter a receipt reference.")

    with history:
        if account.history:
            st.dataframe([
                {"Date": row["session_date"], "Service": row["summary_code"].replace("_", " ").capitalize()}
                for row in account.history
            ], hide_index=True)
        else:
            st.info("No completed service activity in this session.")


if __name__ == "__main__":
    show()
