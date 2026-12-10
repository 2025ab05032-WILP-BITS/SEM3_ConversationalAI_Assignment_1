# Screenshots to capture

The appendix needs evidence of confirmation before a change, recovery from a failure and memory after a restart. The assignment also requests BITS Prayogshala screenshots for verification. Capture these screens on the course environment when available. Use only the shipped synthetic dataset, and show the scenario title, request and outcome in each image.

From the repository root, start the application and open http://127.0.0.1:8501.

~~~powershell
python -m streamlit run app.py --server.headless true
~~~

| Done | Screen and action | What to show | Save as |
|---|---|---|---|
| [ ] | **User → Chat**. Enter "Submit reading 5500" on a fresh Nov 21 synthetic session. | The requested meter reading, the confirmation prompt and the pending approval controls. Capture this before approving. | 01-reading-awaiting-approval.png |
| [ ] | Approve the same request once in **User → Chat**. | The affirmative action and its receipt. The result should refer to the same meter, reading and date. | 02-reading-approved-receipt.png |
| [ ] | **Developer → Demo & Evidence**. Select **Retry and save one reading** and click **Run scenario**. | The before-approval row, the final one-reading/one-episode check, and the tool timeline showing the failed attempt followed by success. Use a second image if the timeline sits below the fold. | 03-retry-and-single-write.png |
| [ ] | In **Demo & Evidence**, run **Reading confirmation after restart**. | The pending reading before restart, the later approval, the receipt returned on a repeated yes and the final count. Keep the selected audit session or session identifiers visible where possible. | 04-confirmation-after-restart.png |
| [ ] | In **Demo & Evidence**, run **Memory across three dated sessions**. | The checks for all three processes, including recall, replacement, deletion and the final outage clarification. Use the audit session selector for a follow-up screenshot if needed. | 05-dated-memory-and-forget.png |
| [ ] | Return to **User → Chat** and ask "Is there an outage in North?" or "Show my latest bill." | A complete normal interaction on the synthetic account, including the visible result. | 06-normal-chat.png |
| [ ] | Capture the application or terminal inside the BITS Prayogshala session. | The course environment and enough app output or a test result to verify development or testing there. Keep credentials, access tokens and unrelated account details outside the frame. | 07-prayogshala-verification.png |

Save the images beside this file and use the relevant screenshots in the evidence appendix. Console transcripts can also support the three Task 7(c) scenes.
