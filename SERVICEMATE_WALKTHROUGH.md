# Simple Version

# ServiceMate Test Commands for Windows PowerShell 5.1

## Prerequisite — Install Ollama

Install and start Ollama before running the model-backed CLI tests. [Download Ollama for Windows](https://ollama.com/download/windows)

```powershell
# Download the Llama 3.2 3B model used in the CLI tests.
ollama pull llama3.2:3b
```

## 1. Run the automated tests

```powershell
# Open the cloned submission repository.
Set-Location 'C:\Users\rohit\Desktop\BITS_WILP\3rdSem\ConvAI\Assignment\for_submission\gitcode\SEM3_ConversationalAI_Assignment_1'

# Run the full regression suite. All 131 tests passed.
python -m unittest discover -s tests -p 'test*.py'
```

## 2. Import the demo data and verify billing and outages

```powershell
# Choose a fresh SQLite database for this test run.
$db = "runtime/cli-test-$(Get-Date -Format 'yyyyMMdd-HHmmss').sqlite"

# Import the November 2026 snapshot. The command loaded 45 billing records.
python -m service_mate import-billing --db $db --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20

# Look up the sample customer's bill. The command returned BILL_FOUND and a paid bill for INR 577.00.
python -m service_mate bill --db $db --customer 2453076000 --date 2026-11-20 --json

# Check the North service area. The command returned OUTAGE_ACTIVE for planned maintenance.
python -m service_mate outage --db $db --area North --date 2026-11-20 --json
```

## 3. Submit and check a bill review in offline chat

```powershell
# Start offline chat with backend failure simulation disabled.
python -m service_mate chat --offline --db $db --customer 2453076000 --date 2026-11-21 --failure-rate 0
```

Enter these messages one at a time at the `You>` prompt. Use the exact reply `yes` to confirm the request.

```text
Show my November bill.
You missed 42 units.
It's the amount missing.
Actually, make it 45 units.
yes
Any update on that request?
/exit
```

**Observed result.** ServiceMate submitted **BR-1042** for **45 kWh** of missing usage and confirmed that the request was **open for review**.

## 4. Verify Ollama-backed retry and outage handling

```powershell
# Choose a separate folder for the reliability test database and audit logs.
$run = 'runtime/cli-variations-' + (Get-Date -Format 'yyyyMMdd-HHmmss')

# Set the database path for the reliability tests.
$db = Join-Path $run 'billing.sqlite'

# Import the same 45-record snapshot into the fresh database.
python -m service_mate import-billing --db $db --csv data/Sample_billing_data_45.csv --service-data data/service_areas_outages.json --period 2026-11 --due-date 2026-11-25 --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20

# Store the arguments shared by both Ollama-backed tests.
$chatArgs = @('--db', $db, '--customer', '2453076000', '--model', 'llama3.2:3b', '--date', '2026-11-21')
```

### Bill lookup retry

```powershell
# Simulate two bill lookup failures followed by success and record the attempts in JSONL.
python -m service_mate chat @chatArgs --failure-rate 0 --failure-script 'get_bill=fail,fail,ok' --log "$run/bill-third-attempt.jsonl"
```

Enter `Show my latest bill.` and then `/exit`. **Observed result.** The audit log shows two failed attempts followed by `BILL_FOUND` on the third attempt.

### Outage circuit breaker

```powershell
# Exercise the outage circuit breaker and record its recovery probe in JSONL.
python -m service_mate chat @chatArgs --failure-rate 0 --failure-script 'get_outage=fail,fail,fail,fail,ok' --log "$run/outage-probe.jsonl"
```

Enter `Outage in North.` **Observed result.** The first request exhausted three attempts. The next recorded request made one failed recovery probe, where the audit record ends.

## 5. Install and launch the Streamlit UI

```powershell
# Choose a short virtual environment path to avoid Windows path-length issues.
$uiVenv = Join-Path $env:LOCALAPPDATA ("sm-ui-" + (Get-Date -Format "yyyyMMdd-HHmmss"))

# Create the virtual environment for the UI.
python -m venv $uiVenv

# Select the Python executable inside the new environment.
$uiPython = Join-Path $uiVenv 'Scripts\python.exe'

# Install the pinned UI dependencies, including Streamlit 1.68.0.
& $uiPython -m pip install -r requirements-ui.txt

# Start the ServiceMate web app.
& $uiPython -m streamlit run app.py
```

**Observed result.** Streamlit started successfully at [http://127.0.0.1:8501](http://127.0.0.1:8501).


# Detailed version is below

# ServiceMate V34 walkthrough

Use this guide to run ServiceMate from PowerShell or Streamlit. The examples use synthetic account **2453076000** and the demo date **November 21, 2026**. On that date, North has an active outage, East is clear, and the latest saved meter reading is 5,487 kWh.

## Before you start

Open PowerShell in the project folder.

```powershell
Set-Location "C:\Users\rohit\Desktop\BITS_WILP\3rdSem\ConvAI\Assignment\SEM3_ConversationalAI_Assignment_1"
```

To use model-assisted chat, check that Ollama can list the models installed on your machine.

```powershell
ollama list
```

If that command cannot connect, open a second PowerShell window and run `ollama serve`. This walkthrough uses `llama3.2:3b`. If it is missing, run `ollama pull llama3.2:3b` once while Ollama is running.

## Command-line walkthrough

### 1. Prepare a demo database

Run this setup in the PowerShell window you will use for the walkthrough. The import loads the 45 synthetic accounts into `runtime/cli-demo/billing.sqlite`. Rerunning the import with the same inputs preserves the existing demo records.

```powershell
$run = 'runtime/cli-demo'
$db = "$run/billing.sqlite"
$account = '2453076000'
$day = '2026-11-21'
$model = 'llama3.2:3b'

python -m service_mate import-billing --db $db `
  --csv data/Sample_billing_data_45.csv `
  --service-data data/service_areas_outages.json `
  --period 2026-11 --due-date 2026-11-25 `
  --previous-reading-date 2026-10-20 --present-reading-date 2026-11-20

$chatArgs = @('--db', $db, '--customer', $account, '--model', $model)
```

Expect **Imported 45 billing records** on the first run. To repeat the walkthrough with a clean database, use a new value for `$run` before running the setup block. To try a different synthetic account, change `$account` and rerun the `$chatArgs` assignment.

### 2. Run a direct bill or outage lookup

These commands query SQLite and work with Ollama stopped. Add `--json` to either command to print the result as JSON.

```powershell
python -m service_mate bill --db $db --customer $account --period 2026-11 --date $day
python -m service_mate outage --db $db --area North --date $day
```

### 3. Chat with ServiceMate

Start an interactive session. Ollama interprets service requests, and the service tools look up and validate the records.

```powershell
python -m service_mate chat @chatArgs --date $day --log "$run/chat.jsonl"
```

Type these lines **one at a time** at the `You>` prompt. Check that the proposed reading or preference is correct before entering `yes`.

```text
Show my latest bill.
Check for an outage in East. If there is an outage, show my latest bill.
Submit reading 5500
yes
Remember North as my preferred outage area.
yes
/exit
```

East is clear on the demo date, so ServiceMate skips the conditional bill lookup. After the reading is saved, copy its receipt reference. Use `Find receipt` followed by that reference to look it up later. Enter `no` to decline a pending reading or preference, `/help` for terminal help, or `/exit` to leave.

### 4. Check memory in a new session

Keep the same database and account, then start a session dated November 22.

```powershell
python -m service_mate chat @chatArgs --date 2026-11-22 --log "$run/chat.jsonl"
```

Type the following lines. The outage question should use the preferred area you saved. After forgetting the preference, ServiceMate should ask which area to check.

```text
What was my last service request?
What do you remember about me?
Any outage?
forget preferred area
Any outage?
/exit
```

### 5. File a Bill Review from PowerShell

Paste the whole block into PowerShell. It starts the same Bill Review conversation used by Streamlit.

```powershell
$review = @'
from datetime import date
from pathlib import Path
import sys

from service_mate.bill_review import BillReviewConversation

db = Path(sys.argv[1]).resolve()
review = BillReviewConversation(
    db, sys.argv[2], date.fromisoformat(sys.argv[3]), db.parent / 'review-audit'
)

print('Bill Review. Type /exit to leave.')
while True:
    try:
        text = input('You> ').strip()
    except (EOFError, KeyboardInterrupt):
        break
    if text == '/exit':
        break
    if text:
        print('ServiceMate:', review.turn(text).replace('**', ''))
'@

python -c $review $db $account $day
```

Type these lines at the `You>` prompt. ServiceMate checks the November bill, clarifies what the 42 kWh means, and files a local demo review after you confirm.

```text
My November bill looks wrong. You missed 42 units.
It's the amount missing.
Yes, please.
Any update on that request?
/exit
```

Rerun `python -c $review $db $account $day` and ask for an update again to check that the reference was saved. The first request in a fresh database receives **BR-1042**. To check a review filed in the default Streamlit workspace, use `runtime/streamlit/billing.sqlite` in place of `$db` and use the same account.

### 6. Demonstrate a retry and inspect model calls

Start a chat using a scripted failure. Type `Outage in North`, then `/exit`. The first backend attempt fails and the next one succeeds.

```powershell
python -m service_mate chat @chatArgs --date $day `
  --failure-script 'get_outage=fail,ok' --log "$run/retry.jsonl"
```

Inspect the audit log to see the model result, token counts, and tool attempts.

```powershell
Get-Content "$run/retry.jsonl" |
  ForEach-Object { $_ | ConvertFrom-Json } |
  Where-Object { $_.event -in 'model_end', 'tool_attempt', 'tool_end' } |
  Format-Table event, tool, status, code, input_tokens, output_tokens
```

For a seeded workload with a 20% failure probability per eligible tool attempt, replace `--failure-script 'get_outage=fail,ok'` with `--failure-rate 0.20 --failure-seed 1`.

## Streamlit walkthrough

### 1. Launch the app

From the project folder, install the UI dependency once and start the app.

```powershell
python -m pip install -r requirements-ui.txt
python -m streamlit run app.py
```

Open [ServiceMate](http://127.0.0.1:8501) if the browser does not open automatically. On later runs, use just the second command. Press **Ctrl+C** in the Streamlit terminal to stop it.

Streamlit imports the demo snapshot automatically on first launch. Its default database is `runtime/streamlit/billing.sqlite`. The CLI walkthrough above uses `runtime/cli-demo/billing.sqlite`.

### 2. Use the customer chat

1. Open **User** in the left sidebar. Choose **Account 2453076000** from the **Account** selector.
2. Type a message such as “Show my latest bill” or “Check for an outage in North”. Use the same chat to submit a meter reading, look up a receipt, or ask about a saved preference.
3. To file a bill review, type “My November bill looks wrong. You missed 42 units.” When ServiceMate asks what the 42 kWh means, reply “It’s the amount missing.” Review the proposed request and answer “Yes, please.”
4. Ask “Any update on that request?” to check the saved BR reference. When you change accounts, the chat opens a fresh conversation for the account you selected. Return to the original account to look up its saved request.

### 3. Choose a developer session

1. Open **Developer** in the sidebar, select **Demo & Evidence**, and expand **Start a demo session**.
2. Set **Synthetic account** to **2453076000** and **Session date** to **November 21, 2026**.
3. Choose **Keep current database** to carry saved records into the new session. Choose **Fresh isolated database** to repeat the walkthrough from a clean snapshot.
4. Select **llama3.2:3b** under **Ollama model** for this walkthrough. Use prompt **v3**, execution mode **react**, and **0%** random tool failures for the first run.
5. Click **Start session**, then select **Chat tools**. Developer session settings apply to the developer tools. The **User** chat uses the standard demo session date and its own conversation.

### 4. Use the guided Chat tools

| Try | Steps |
| --- | --- |
| Look up a bill | Click **Check bill**, choose **Latest bill** or **Billing period**, then click **Look up bill**. For **Billing period**, enter `2026-11`. |
| Check an outage | Click **Check outage**, select **North**, then click **Look up outage**. |
| Try a conditional request | In **Check outage**, select **East** and set **Bill lookup** to **Show bill only if the outage is active**. Click **Look up outage** and check that the bill lookup is skipped. |
| Submit a reading | Click **Submit meter reading**, enter `5500` kWh and **November 21, 2026**, then click **Review reading**. Check the details and click **Confirm reading**. Copy the receipt reference. |
| Find a receipt | Click **Find receipt**, paste the reference, then click **Look up receipt**. |

For a conditional meter reading, choose **East** under **Require a clear outage check in** before clicking **Review reading**. ServiceMate checks the outage first and then asks for confirmation if the area is clear.

For a **live model demo**, turn on **Use Ollama for guided requests** before clicking **Check bill → Look up bill**. Under the reply, check the model name, call count, and input and output token counts. You can also type the sample requests from the terminal walkthrough directly into Chat. Guided actions run directly when the switch is off.

### 5. File and check a guided Bill Review

1. In **Developer**, select **Bill Review**. Click **Try the November bill example** when starting a fresh conversation, or type `My November bill looks wrong. You missed 42 units.`
2. Choose **Amount missing**. ServiceMate will ask whether to file a review for 42 kWh of missing usage.
3. Click **Submit review** after checking the bill and amount. Copy the **BR** reference and check that it appears under **Saved requests**.
4. Click **Check latest request**, ask “Any update on that request?”, or enter the BR reference. To verify persistence, start a new session with the same synthetic account and **Keep current database**, then check the status again.

### 6. Inspect receipts and manage preferences

1. In **Developer**, open **My Service → Saved preferences**. Select **North** under **Preferred outage area**, click **Review preference**, and then click **Save preference**.
2. In **Demo & Evidence**, start a session for **November 22** with the same account and **Keep current database**. In **Chat tools**, ask `What do you remember about me?`
3. To remove the preference, return to **My Service → Saved preferences**, select the preference, tick **Confirm deletion of the selected preference**, and click **Forget preference**.
4. Use **Reading receipts** to see saved readings or verify a reference. Use **This session** to inspect completed service activity from the current session.

### 7. Run and verify demo scenarios

In **Developer**, open **Demo & Evidence → Scenario runner**, choose a scenario, and click **Run scenario**. Each preset uses a fresh demo database.

- **Retry and save one reading** shows a failed attempt, a successful retry, and one saved reading.
- **Three failures, blocked call, and recovery** shows the open circuit. Wait at least 31 seconds after it opens, then click **Run recovery probe**.
- **Commit followed by timeout** verifies the saved receipt after the response is lost.
- **Unavailable outage with independent bill** shows that the bill lookup can succeed when the outage tool is unavailable.
- **Reading confirmation after restart** shows that the pending operation can be resumed.
- **Memory across three dated sessions** shows preference recall, replacement, and deletion.
- **Conditional bill and ReAct comparison** compares the outcome with the static baseline.
- **Seeded 20% failure workload** runs a repeatable sequence with random tool failures enabled.
- **First-service recall after five distractors** compares which conversation turns the memory strategies retain.

Compare **Expected** and **Actual** in the result table. Use **Download audit JSONL** to save the trace. **Current session trace** shows model and tool activity from your active session. **Evaluation** shows recorded model results and memory comparisons.

For the full command reference and case list, see the [complete local guide](COMPLETE_GUIDE.md) and [test plan](data/test_plan.md).
