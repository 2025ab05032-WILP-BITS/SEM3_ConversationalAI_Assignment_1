"""Customer chat, guided requests, and confirmation controls."""

from dataclasses import replace
from datetime import date
import sqlite3

import streamlit as st

from service_mate.agent import Reply
from service_mate.contracts import Bill, Outage, parse_period
from service_mate.intents import Condition, Dependency, Intent, IntentKind
from service_mate.tools import PendingReading, ReadingReceipt

from ui.backend import AccountView, ChatTurn, CustomerSession


AREAS = ("North", "East", "South", "West")
PREFERENCES = {"preferred_area": "Preferred outage area", "reply_style": "Reply style"}
WARNINGS = {
    "APPROVAL_CHANGED", "BILL_SCOPE_REFUSED", "READING_SCOPE_REFUSED", "READING_INVALID",
    "READING_CONFLICT", "CIRCUIT_OPEN", "MODEL_UNAVAILABLE", "TOOL_UNAVAILABLE",
    "READING_SUBMIT_FAILED", "CLARIFICATION_REQUIRED", "TURN_TIMEOUT",
}


def sync_privacy_widgets(session: CustomerSession) -> None:
    """Clear widgets that could still hold a previous session's preferences or outdated values."""
    revision = (session.session_id, session.transcript_revision)
    if st.session_state.get("chat_privacy_revision") != revision:
        st.session_state.pop("chat_edit", None)
        st.session_state.pop("reading_guard_area", None)
        st.session_state["chat_privacy_revision"] = revision


def send(session: CustomerSession, text: str, plan: tuple[Intent, ...] | None = None, *,
         approval: str | None = None, force_model: bool = False) -> Reply:
    """Run a customer turn and show model or tool progress while it completes."""
    with st.status("ServiceMate is working…", expanded=False) as status:
        def progress(event, fields):
            """Translate session events into updates for the Streamlit status widget."""
            if event == "model_start":
                status.update(label=f"Interpreting request with Ollama ({session.settings.model})…")
            elif event == "tool_attempt" and fields["status"] == "FAILED":
                status.update(label="A service tool failed. Checking whether it can recover…")
            elif event == "reading_reconciliation":
                status.update(label="Checking for a saved reading receipt…")

        try:
            reply = session.turn(text, plan, approval=approval, force_model=force_model, on_event=progress)
            sync_privacy_widgets(session)
            return reply
        except (OSError, sqlite3.Error):
            status.update(label="ServiceMate could not complete the request", state="error")
            reply = Reply("The database or audit file is unavailable. Check for a saved receipt "
                          "before resubmitting a reading.", ("TOOL_UNAVAILABLE",))
            session.transcript.append(ChatTurn(text, reply))
            return reply


def _rupees(paise: int) -> str:
    """Format a paise amount as rupees for display in the chat."""
    rupees, fraction = divmod(abs(paise), 100)
    sign = "−" if paise < 0 else ""
    return f"{sign}₹{rupees:,}.{fraction:02d}"


def _bill_card(data: Bill, detailed: bool) -> None:
    """Render the bill summary and show the charge breakdown when requested and available."""
    with st.container(border=True):
        st.markdown(f"**Bill {data.bill_id}**")
        amount, due, status = st.columns(3)
        amount.metric("Amount", _rupees(data.amount_paise))
        due.metric("Due date", data.due_date.strftime("%d %b %Y"))
        status.metric("Status", data.status.value.title())
        st.caption(f"Billing period · {data.period}")
        if data.breakdown is not None:
            detail = data.breakdown
            with st.expander("Billing breakdown", expanded=detailed):
                st.write(f"Consumption · {detail.consumption_kwh:,} kWh")
                st.write(f"Current bill · {_rupees(detail.current_bill_paise)}")
                st.write(f"Arrears · {_rupees(detail.arrears_paise)}")
                st.write(f"Tax · {_rupees(detail.tax_9_percent_paise)}")
                st.write(f"Subsidy · {_rupees(detail.subsidy_subtotal_paise)}")


def render_reply(reply: Reply, *, detailed: bool = False) -> None:
    """Show a reply using the appropriate cards, warnings, and text for its service outcomes."""
    if not reply.steps:
        if WARNINGS.intersection(reply.outcomes):
            st.warning(reply.text)
        else:
            st.write(reply.text)
        return
    for step in reply.steps:
        data = step.data
        if isinstance(data, Bill):
            _bill_card(data, detailed)
        elif isinstance(data, Outage):
            st.warning(f"**Active outage in {data.area_id.title()}**  \n"
                       f"{data.summary_code.replace('_', ' ').capitalize()} · "
                       f"{data.start_date:%d %b} to {data.end_date:%d %b %Y} (end date excluded)")
        elif isinstance(data, ReadingReceipt):
            st.success(f"**{data.value_kwh:,} kWh saved** · Meter {data.meter_id} · {data.reading_date:%d %b %Y}")
            st.caption("Receipt reference")
            st.code(data.operation_id, language=None)
        elif isinstance(data, PendingReading):
            st.write("Review the meter reading before confirming.")
        elif step.code in WARNINGS:
            st.warning(step.text)
        elif step.code == "OUTAGE_CLEAR":
            st.success(step.text)
        else:
            st.write(step.text)


def _render_model_tokens(model_tokens: tuple[tuple[int | None, int | None], ...] | None, model: str) -> None:
    """Show model usage or indicate that the request was handled directly."""
    if model_tokens is None:
        st.caption("Model token usage unavailable")
    elif not model_tokens:
        st.caption("Direct handling · 0 model calls")
    else:
        inputs, outputs = zip(*model_tokens)
        input_count = "unavailable" if None in inputs else f"{sum(inputs):,}"
        output_count = "unavailable" if None in outputs else f"{sum(outputs):,}"
        count = len(model_tokens)
        calls = "1 model call" if count == 1 else f"{count} model calls"
        st.caption(f"Ollama · {model} · {calls} · Input tokens {input_count} · Output tokens {output_count}")


def approval_panel(session: CustomerSession, account: AccountView, *, prefix: str) -> None:
    """Show the actions available for the item currently waiting for customer approval."""
    if account.approval_target is None:
        return
    with st.container(border=True):
        response = "yes"
        if account.reading is not None:
            reading = account.reading
            approved = reading["state"] == "APPROVED"
            st.subheader("Resume approved reading" if approved else "Review meter reading")
            st.write(f"**{reading['value_kwh']:,} kWh** · Meter {reading['meter_id']} · {reading['reading_date']}")
            st.caption("Use the saved approval to continue this operation." if approved
                       else "ServiceMate will save the reading after you confirm.")
            label = "Resume" if approved else "Confirm reading"
            response = "continue" if approved else "yes"
        else:
            proposal = account.preference_proposal
            if proposal.get("operation") == "forget":
                st.subheader("Delete saved preferences?")
                st.write(PREFERENCES.get(proposal["key"], "All preferences"))
                label = "Delete preference"
            else:
                st.subheader("Save this preference?")
                st.write(f"{PREFERENCES[proposal['key']]} · **{proposal['value'].title()}**")
                label = "Save preference"

        can_edit = prefix == "chat" and account.reading is not None and response == "yes"
        actions = st.columns(3 if can_edit else 2)
        if actions[0].button(label, key=f"{prefix}_approve", type="primary", width="stretch"):
            send(session, response, approval=account.approval_target)
            st.rerun()
        if actions[1].button("Cancel", key=f"{prefix}_cancel", width="stretch"):
            send(session, "no", approval=account.approval_target)
            st.rerun()
        if can_edit and actions[2].button("Edit reading", width="stretch"):
            reply = send(session, "no", approval=account.approval_target)
            if "READING_CANCELED" in reply.outcomes:
                st.session_state["chat_edit"] = {**account.reading, "area": st.session_state.get("reading_guard_area")}
                st.session_state["chat_action"] = "Submit meter reading"
            st.rerun()


def _guided_request(session: CustomerSession, force_model: bool) -> None:
    """Collect structured inputs for a guided bill, outage, or reading request."""
    action = st.session_state.get("chat_action")
    if action == "Check bill":
        with st.form("bill_lookup"):
            by = st.radio("Look up by", ["Latest bill", "Billing period", "Bill ID"], horizontal=True)
            query = st.text_input("Billing period or bill ID", placeholder="2026-11 or B…", max_chars=40)
            if st.form_submit_button("Look up bill", type="primary"):
                query = query.strip().upper()
                if by == "Latest bill":
                    send(session, "Show my latest bill.", (Intent(IntentKind.BILL),), force_model=force_model)
                elif not query:
                    st.error("Enter a billing period or bill ID.")
                    return
                elif by == "Billing period":
                    try:
                        period = parse_period(query)
                    except ValueError:
                        st.error("Enter a valid period in YYYY-MM format.")
                        return
                    send(session, f"Show my bill for {period}.", (Intent(IntentKind.BILL, period=period),),
                         force_model=force_model)
                else:
                    send(session, f"Show my bill {query}.", (Intent(IntentKind.BILL, bill_id=query),),
                         force_model=force_model)
                st.session_state.pop("chat_action", None)
                st.rerun()
    elif action == "Check outage":
        with st.form("outage_lookup"):
            area = st.selectbox("Service area", AREAS)
            follow_up = st.selectbox("Bill lookup", [
                "Skip bill lookup", "Also show latest bill", "Show bill only if the outage is active",
                "Show bill only if the area is clear",
            ])
            if st.form_submit_button("Look up outage", type="primary"):
                request = f"Check for an outage in {area}."
                plan = (Intent(IntentKind.OUTAGE, area=area.upper()),)
                if follow_up != "Skip bill lookup":
                    message, dependency = {
                        "Also show latest bill": ("Also show my latest bill.", None),
                        "Show bill only if the outage is active": (
                            "If there is an outage, show my latest bill.", Dependency(0, Condition.ACTIVE)),
                        "Show bill only if the area is clear": (
                            "If there is no outage, show my latest bill.", Dependency(0, Condition.CLEAR)),
                    }[follow_up]
                    request = f"{request} {message}"
                    plan += (Intent(IntentKind.BILL, when=dependency),)
                send(session, request, plan, force_model=force_model)
                st.session_state.pop("chat_action", None)
                st.rerun()
    elif action == "Submit meter reading":
        draft = st.session_state.get("chat_edit", {})
        with st.form("meter_reading"):
            value = st.number_input("Meter reading (kWh)", min_value=0, max_value=999999,
                                    value=draft.get("value_kwh"), step=1, placeholder="Enter the full meter reading")
            initial_date = date.fromisoformat(draft["reading_date"]) if draft else session.day
            day = st.date_input("Reading date", value=initial_date)
            guard_options = ("No outage check", *AREAS)
            guard = draft.get("area") or guard_options[0]
            area = st.selectbox("Require a clear outage check in", guard_options, index=guard_options.index(guard))
            if st.form_submit_button("Review reading", type="primary"):
                if value is None:
                    st.error("Enter the reading in kWh.")
                    return
                detail = f"a meter reading of {value} kWh on {day}."
                reading = Intent(IntentKind.READING, reading_kwh=value, reading_date=day.isoformat())
                st.session_state["reading_guard_area"] = area
                if area == "No outage check":
                    send(session, f"Submit {detail}", (reading,), force_model=force_model)
                else:
                    guarded_reading = replace(reading, when=Dependency(0, Condition.CLEAR))
                    conditional = f"Check for an outage in {area}. If there is no outage, submit {detail}"
                    send(session, conditional,
                         (Intent(IntentKind.OUTAGE, area=area.upper()), guarded_reading), force_model=force_model)
                st.session_state.pop("chat_edit", None)
                st.session_state.pop("chat_action", None)
                st.rerun()
    elif action == "Find receipt":
        with st.form("receipt_lookup"):
            reference = st.text_input("Receipt reference", max_chars=32)
            if st.form_submit_button("Look up receipt", type="primary"):
                if not reference.strip():
                    st.error("Enter a receipt reference.")
                    return
                send(session, f"Find receipt {reference.strip()}")
                st.session_state.pop("chat_action", None)
                st.rerun()


def show() -> None:
    """Render the developer chat, including guided requests, approval controls, and the transcript."""
    session = st.session_state["customer_session"]
    account = session.account_view()
    sync_privacy_widgets(session)
    st.title("Chat")
    st.caption(f"Backend failures {session.failure_rate:.0%} · seed {session.failure_seed}")
    if not session.transcript:
        st.write("Check your electricity bill, look up a power outage, or submit a meter reading.")
    force_model = st.toggle(
        "Use Ollama for chat and guided requests", key="_chat_force_model",
        value=st.session_state.get("chat_force_model", False),
        help="Use Ollama to interpret guided bill, outage, and meter-reading requests, "
             "as well as typed bill-review messages, preference questions, and reading shortcuts. "
             "Confirmations, cancellations, and receipt lookups run directly.",
    )
    st.session_state["chat_force_model"] = force_model
    if force_model:
        st.caption(f"Request interpretation · {session.settings.model}")
    actions = st.columns(4)
    labels = ("Check bill", "Check outage", "Submit meter reading", "Find receipt")
    for column, label in zip(actions, labels):
        if column.button(label, width="stretch", disabled=account.approval_target is not None):
            st.session_state["chat_action"] = label
            st.session_state.pop("chat_edit", None)

    for turn in session.transcript:
        if isinstance(turn, tuple):  # Active sessions may still have older transcript entries.
            turn = ChatTurn(*turn)
        with st.chat_message("user"):
            st.text(turn.text)
        with st.chat_message("assistant", avatar=":material/bolt:"):
            render_reply(turn.reply, detailed=account.preferences.get("reply_style") == "DETAILED")
            _render_model_tokens(turn.model_tokens, session.settings.model)

    if account.approval_target is not None:
        approval_panel(session, account, prefix="chat")
    else:
        _guided_request(session, force_model)

    prompt = st.chat_input("Type a message to ServiceMate", max_chars=1200)
    if prompt:
        st.session_state.pop("chat_action", None)
        send(session, prompt, approval=account.approval_target, force_model=force_model)
        st.rerun()


if __name__ == "__main__":
    show()
