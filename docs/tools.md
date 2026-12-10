# ServiceMate tools and reading safety

`service_mate/tool_specs.py` is the source of the argument schemas shown to the ReAct model. Dates use ISO YYYY-MM-DD, billing periods use YYYY-MM, and operation IDs use 32 hexadecimal digits. Customer identity comes from the session. The model cannot supply or switch that identity.

| Tool | Effect | Customer-supplied fields | Ownership and confirmation |
| --- | --- | --- | --- |
| `get_bill` | Read | Optional bill ID or period. Without either, return the latest bill visible on the session date. | SQL restricts the lookup to the current customer's bills. |
| `get_outage` | Read | Required known service area. | Returns only public service-area status. |
| `prepare_reading` | Stage a proposal | Whole-number kWh value, reading date, optional meter ID. | The meter must belong to the current customer. The proposal asks for confirmation before a reading is written. |
| `submit_reading` | Save a reading | The agent supplies the operation ID from the authorized request. | The operation must be durably approved. The save rechecks meter ownership, date, latest value, and maximum delta. |
| `get_reading_receipt` | Read | Receipt operation ID. | The committed operation and matching reading must belong to the current customer. |
| `cancel_reading` | Discard a proposal | The agent supplies the pending operation ID. | An explicit refusal or cancel command discards the owned proposal. Expired proposals are cleaned up without changing stored readings. |

A proposal starts at `PENDING_APPROVAL`. An exact approval changes the operation to `APPROVED` and commits that state before dispatch. A process can resume a durably approved operation with `continue`. If the reading is outside the permitted window or its meter or value is no longer valid, the operation is canceled before any reading is written. The agent also checks restored approvals on session start.

The operation ID is stable across retries. A unique meter/date pair limits the account to one operation for that reading date. A canceled proposal can be replaced in the same transaction that inserts the corrected proposal. An unchanged request for a committed reading returns its receipt. A different value for the committed date conflicts.

The write transaction inserts the reading, changes the operation to `COMMITTED`, and inserts the service episode. A SQLite write lock serializes validation and insertion, and the reading and episode each have a unique operation ID. Commit-timeout recovery checks for the matching committed operation and reading before retrying or claiming success. A repeated approval can read that receipt; it cannot create a second reading or episode.
