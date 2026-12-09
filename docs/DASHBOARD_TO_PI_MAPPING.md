# Dashboard Backend ↔ Pi Mapping

**Document:** DASHBOARD_TO_PI_MAPPING.md  
**Purpose:** Map every Dashboard backend action (start/stop experiment, fetch state, submit feedback, update config) to the Pi API. Verify HTTP method, path, schema; detect frontend-only state, dashboard-side fake runs, config not reaching Pi.

**Current state:** The codebase is single-node: backend runs on the same machine as hardware (Pi detection). There is no Pi HTTP client yet. This document describes required mapping and fixes.

---

## 1. Start Experiment

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** `app/api/routers/experiments.py` | `POST /api/experiments` → `ExperimentManager.create_experiment()` in-memory; generates run_id locally; sets `StateStore` mode to RUNNING. | Dashboard backend MUST proxy to Pi: `POST <PI_BASE>/run/start` with body `{"rock_type": request.rock_type, "notes": request.notes}`. Return to client the `run_id` and `started_at` from Pi. | **BROKEN:** Dashboard creates “fake” runs locally. No Pi call. |
| **Frontend** | Calls `POST /api/experiments` (dashboard backend). | No change: frontend continues to call Dashboard backend; backend must call Pi. | — |

**Fix:**  
- Add a Pi client (e.g. `app/core/pi_client.py`) with `start_run(rock_type, notes) -> {run_id, started_at}` calling `POST <PI_BASE>/run/start`.  
- In `experiments.py`, when Pi is configured: call Pi client; on success, return Pi’s `run_id` and `started_at`; do NOT create experiment in `ExperimentManager` as truth. Optionally cache current run_id for display only.  
- When Pi is unreachable: return 503 or 502 with clear message; do NOT create local experiment as authority.

**Contract:**  
- HTTP: `POST /run/start`  
- Request: `{"rock_type": str, "notes": str | null}`  
- Response: `{"run_id": str, "started_at": float, "message": str}`  
- Timeout: 30s; retry: 0.

---

## 2. Stop Experiment

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** `app/api/routers/experiments.py` | `POST /api/experiments/{id}/stop` → `ExperimentManager.stop_experiment(id)` in-memory; sets mode IDLE. | Dashboard backend MUST call Pi: `POST <PI_BASE>/run/stop` with body `{"run_id": experiment_id}` (or omit to stop current). Return Pi response to client. | **BROKEN:** Stop is local only. |
| **Frontend** | Calls `POST /api/experiments/{id}/stop`. | No change. | — |

**Fix:**  
- Pi client: `stop_run(run_id=None) -> {run_id, stopped_at, message}` calling `POST <PI_BASE>/run/stop`.  
- In `experiments.py`: call Pi client; on success return Pi response; clear any local cache of current run; do NOT rely on local ExperimentManager as truth.  
- If Pi unreachable: 503; do NOT mark run as stopped locally as authority.

**Contract:**  
- HTTP: `POST /run/stop`  
- Request: `{"run_id": str}` optional  
- Response: `{"run_id": str, "stopped_at": float, "message": str}`  
- Timeout: 30s.

---

## 3. Fetch State (FSM, PM, Baseline, Config Hash)

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** `app/api/routers/system.py` | `GET /api/system/state` → `StateStore.get_system_state()` in-memory (mode, baseline). | For two-node: backend MUST proxy from Pi: `GET <PI_BASE>/state/current`. Return Pi JSON (or map to existing `SystemStateResponse`). | **BROKEN:** State is local only. |
| **Backend** `app/api/routers/pm.py` | `GET /api/pm/current` → `StateStore.get_latest()` (local sensor ring buffer). | For two-node: backend MUST proxy: `GET <PI_BASE>/state/current` and use `pm25` from response, or Pi exposes dedicated PM endpoint; prefer single `/state/current` for consistency. | **BROKEN:** PM is local only. |
| **Backend** `app/api/routers/context.py` | `GET /api/context/current` → `ContextAnalyzer.analyze()` (local sensors). | For two-node: Pi should expose context (temp, humidity, light, integrity) either in `/state/current` or a separate `/context/current`. Dashboard backend proxies to Pi. | **BROKEN:** Context is local only. |

**Fix:**  
- Add Pi client methods: `get_state() -> dict` (GET /state/current).  
- When “Pi mode” is enabled:  
  - `/api/system/state` → proxy or map from Pi `get_state()`.  
  - `/api/pm/current` → use `state["pm25"]` and `state["timestamp"]` from Pi.  
  - `/api/context/current` → if Pi has `/context/current`, proxy; else map from `/state/current` if Pi embeds context there.  
- When Pi unreachable: return 503 or cached last-known state with a `stale: true` or `pi_unreachable: true` flag so frontend can show “Disconnected”.

**Contract:**  
- HTTP: `GET /state/current`  
- Response: see PI_API_SPEC.md §2.  
- Timeout: 10s; retry 1–2x for polling.

---

## 4. Submit Feedback

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** | No `/api/feedback/submit` route found. | Dashboard backend MUST expose e.g. `POST /api/feedback/submit` and proxy to Pi: `POST <PI_BASE>/feedback/submit` with body `{notes, label?, flags?, run_id?}`. | **MISSING:** No feedback submission to Pi. |
| **Frontend** `feedback/script.js` | Logs and history are in-memory only; camera “simulate”; no backend call for feedback. | Frontend should call Dashboard backend `POST /api/feedback/submit` with notes/labels; backend forwards to Pi. | **MISSING:** No feedback API usage. |

**Fix:**  
- Add `POST /api/feedback/submit` in Dashboard backend (new router or under existing). Body: `{notes, label?, flags?, run_id?}`. Backend calls Pi `POST /feedback/submit`; return Pi response or 502 on Pi failure.  
- Frontend: add UI to submit notes/labels and call `POST /api/feedback/submit`.  
- Pi: implement `/feedback/submit` and persist to run folder or global log (see PI_API_SPEC.md).

**Contract:**  
- HTTP: `POST /feedback/submit`  
- Request: `{notes: str, label?: str, flags?: object, run_id?: str}`  
- Response: `{id, run_id, recorded_at}`  
- Timeout: 10s; retry 1x on 5xx.

---

## 5. Update Configuration

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** | No `/api/config` apply or validate route. Config is in `app/settings.py`, `app/hardware/hardware_config.py`, `app/services/analysis/thresholds.py` (code/defaults). | Dashboard backend MUST: (1) Expose `GET /api/config/current` → proxy Pi `GET /config/current`. (2) Expose `POST /api/config/validate` → proxy Pi `POST /config/validate`. (3) Expose `PUT /api/config` → proxy Pi `PUT /config`; treat as active only after Pi returns success. | **MISSING:** Config does not reach Pi. |
| **Frontend** `configuration/script.js` | Parameters (grinding duration, servo speed, etc.) saved to `localStorage` only; no backend call. | Frontend should send config to Dashboard backend; backend validates with Pi and applies on Pi. Dashboard must NOT assume config is active until Pi confirms (e.g. `/state/current` has new `config_hash`). | **BROKEN:** Config never leaves browser. |

**Fix:**  
- Backend: add config router: `GET /api/config/current` (proxy Pi), `POST /api/config/validate` (proxy Pi), `PUT /api/config` (proxy Pi).  
- Frontend: replace localStorage-only save with: call backend validate then apply; show success only when backend returns Pi acceptance; optionally poll `/api/state/current` or `/api/config/current` to show active config hash.  
- Pi: implement `/config/current`, `/config/validate`, `PUT /config` (see PI_API_SPEC.md).

**Contract:**  
- GET /config/current — Pi returns active config + _meta (config_hash, config_timestamp).  
- POST /config/validate — Pi returns {valid, errors?}.  
- PUT /config — Pi accepts and persists; returns {accepted, config_hash, config_timestamp}.  
- Timeout: 15s.

---

## 6. List Experiments / Current Run / Run Summary

| Where | Current behavior | Pi mapping (required) | Status |
|-------|-------------------|----------------------|--------|
| **Backend** `experiments.py` | `GET /api/experiments` → `ExperimentManager.list_experiments()` in-memory. `GET /api/experiments/current` → same, local. | For two-node: `GET /api/experiments` → proxy Pi (e.g. `GET /run` if Pi exposes list). `GET /api/experiments/current` → proxy Pi `GET /run/current`. `GET /api/experiments/{id}/summary` or equivalent → Pi `GET /run/{id}/summary`. | **BROKEN:** List and current are local only. |
| **Frontend** | Calls Dashboard backend. | No change. | — |

**Fix:**  
- Pi client: `get_run_current()`, `get_run_summary(run_id)`, optionally `list_runs()`.  
- Backend: when Pi mode, proxy these to Pi; return Pi response (or map to existing schema). When Pi unreachable, return 503 or empty with `pi_unreachable: true`.

**Contract:**  
- GET /run/current — Pi returns current run or null.  
- GET /run/{id}/summary — Pi returns summary for run_id.  
- Timeout: 10s.

---

## 7. Summary of Fixes

| Issue | Fix |
|-------|-----|
| Dashboard creates runs locally (fake runs) | Proxy start to Pi; use Pi’s run_id only; do not create ExperimentManager as truth. |
| Dashboard stops runs locally | Proxy stop to Pi; do not mark stopped as authority locally. |
| State/PM/context from local store only | Proxy state (and PM/context) from Pi when Pi mode enabled; on disconnect return 503 or stale + flag. |
| No feedback submission to Pi | Add Dashboard `POST /api/feedback/submit` and Pi `/feedback/submit`; persist on Pi. |
| Config only in localStorage / code | Add Dashboard config proxy (current, validate, apply); frontend sends to backend → Pi; active only after Pi confirm. |
| List/current run from local manager | Proxy list/current/summary from Pi. |

---

## 8. Timeout and Retry Strategy (Dashboard Backend)

| Pi call | Timeout | Retry |
|---------|---------|--------|
| GET /health | 5s | 0 |
| GET /state/current | 10s | 1–2 with backoff |
| POST /run/start | 30s | 0 |
| POST /run/stop | 30s | 0 |
| GET /run/current | 10s | 1 |
| GET /run/{id}/summary | 10s | 1 |
| GET /config/current | 15s | 1 |
| POST /config/validate | 15s | 0 |
| PUT /config | 15s | 0 |
| POST /feedback/submit | 10s | 1 on 5xx |

---

*Mapping frozen for audit. Implement Pi client and proxy behavior in Dashboard backend; ensure no frontend-only or dashboard-only authority for runs, config, feedback, or state.*
