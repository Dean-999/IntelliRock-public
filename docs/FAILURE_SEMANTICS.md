# Failure & Disconnect Semantics

**Document:** FAILURE_SEMANTICS.md  
**Purpose:** Define and enforce behavior when Dashboard disconnects mid-run, Pi reboots, Dashboard shows Pi unreachable, and Abort vs Emergency Stop semantics.

---

## 1. Dashboard Disconnects Mid-Run

| Scenario | Behavior |
|----------|----------|
| **Dashboard loses network / closes** | Pi continues the run. FSM, sensors, actuators, and persistence are on Pi. Run is not stopped by Dashboard disconnect. |
| **Dashboard reconnects later** | Dashboard polls Pi `GET /state/current` and `GET /run/current`. If a run is active, Dashboard shows current run_id, phase, PM, baseline. No “catch-up” of missed events required; Dashboard displays current state only. |
| **Operator intent** | If operator wanted to stop the run, they must use Dashboard (or future Pi-local UI) to send `POST /run/stop` when reconnected. Pi does not auto-stop on disconnect. |

**Rule:** Pi is the authority. Run continues until Pi receives stop or completes/fails locally.

---

## 2. Pi Reboots

| Scenario | Behavior |
|----------|----------|
| **Mid-run reboot** | Run state is lost in memory. Pi should persist “current run” identity (e.g. run_id) and FSM state to disk (e.g. in run folder or state file) so that on boot Pi can either resume or mark run as FAILED. Design choice: resume vs fail is Pi implementation. |
| **After reboot** | Pi exposes `GET /state/current` with FSM state (e.g. IDLE if run was lost). `GET /run/current` may return null or last run if Pi persists it. Completed runs in `runs/<run_id>/` remain; only “current” run state is affected. |
| **Dashboard** | On next poll, Dashboard gets Pi response. If Pi returns IDLE and run_id null, Dashboard shows “Idle” and no current run. If Pi returns RUNNING and run_id, Dashboard shows run (Pi resumed). |

**Rule:** Pi must persist enough state (e.g. current run_id, phase) to survive reboot if “resume” is desired; otherwise document “run is lost on reboot”.

---

## 3. Pi Unreachable (Network / Pi Down)

| Scenario | Behavior |
|----------|----------|
| **Dashboard cannot reach Pi** | Dashboard backend (or frontend) receives timeout or connection error when calling Pi. |
| **What Dashboard shows** | (1) Connection status: “Disconnected” or “Pi unreachable”. (2) Live indicators (PM, FSM, baseline): “Unavailable” or last known values with a clear “Stale” or “Disconnected” badge. (3) Do not show “Running” or current run as truth if Pi is unreachable—prefer “Unknown” or “Disconnected”. |
| **Actions (start/stop/config/feedback)** | Start, stop, config apply, feedback submit: return 503 or 502 with message “Pi unreachable”. Do not perform action locally as authority. |
| **Retries** | Per DASHBOARD_TO_PI_MAPPING.md: health 5s timeout, state 10s timeout with 1–2 retries. After failure, mark Pi unreachable until next successful health or state call. |

**Rule:** Dashboard must never present local state as Pi truth when Pi is unreachable. Show “Disconnected” and disable or warn on actions that require Pi.

---

## 4. Abort vs Emergency Stop

| Term | Meaning | Implementation |
|------|--------|----------------|
| **Abort / Stop** | Normal end of run. Pi transitions run to COMPLETED; finalizes data (meta.json, raw.csv); run folder remains. | `POST /run/stop`. Pi FSM goes to IDLE; run is finalized. |
| **Emergency Stop** | Immediate halt of actuators (e.g. servo, LED) for safety; run may be left in FAILED or COMPLETED. Pi must stop motion and any hazardous output as soon as possible. | Pi may expose `POST /emergency/stop` or treat `POST /run/stop` with a flag `emergency: true` as immediate halt + finalize run. Dashboard E-Stop button should call this. |

**Rule:**  
- **Abort:** Normal stop; Pi finalizes run cleanly.  
- **Emergency Stop:** Immediate hardware halt; Pi stops actuators first, then finalizes run (or marks FAILED). Dashboard must have one action that triggers emergency stop on Pi (no local-only E-Stop as authority for hardware).

**Current gap:** Dashboard E-Stop in `dashboard/script.js` only stops local servo state and sets `state.system.mode = 'Error'`; it does not call backend or Pi. For two-node, E-Stop must call Dashboard backend, which calls Pi emergency/stop (or run/stop with emergency flag).

---

## 5. Summary Table

| Event | Pi behavior | Dashboard behavior |
|-------|-------------|--------------------|
| Dashboard disconnects | Run continues. | On reconnect, poll Pi and show current state. |
| Pi reboots | Restore or clear current run; completed runs remain. | Show Pi state after next successful poll. |
| Pi unreachable | N/A. | Show “Disconnected”; do not show local state as truth; return 503 for actions. |
| Abort (normal stop) | `POST /run/stop` → COMPLETED; finalize run. | Proxy stop to Pi. |
| Emergency Stop | Immediate halt actuators; finalize or FAIL run. | Call Pi emergency/stop (or run/stop with flag). |

---

*Failure semantics frozen for audit. Implement Pi-side persistence and emergency endpoint; Dashboard must reflect Pi unreachable and use Pi for E-Stop.*
