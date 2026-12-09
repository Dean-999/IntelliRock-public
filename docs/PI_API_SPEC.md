# Pi-Side API Specification (Authoritative Runtime)

**Document:** PI_API_SPEC.md  
**Purpose:** Enumerate and specify all HTTP endpoints that IntelliRock-Pi (Node B) MUST expose for the two-node system.  
**Note:** This is a DESIGN spec. Pi implementation (e.g. `run_intellirock.py`) is not modified here; only the API contract is defined.

**Base URL:** `http://<PI_HOST>:<PI_PORT>` (e.g. `http://192.168.1.100:8000`). All paths below are relative to base.

---

## 1. Health

### GET /health

**Purpose:** Liveness check; no auth.

| Aspect | Specification |
|--------|----------------|
| **Input** | None. |
| **Output** | `200 OK` body: `{"status": "ok"}`. |
| **Side effects** | None. |
| **Timeout** | Client: 5s. |

---

## 2. State

### GET /state/current

**Purpose:** Single source of truth for live FSM state, PM, baseline, and active config identity.

| Aspect | Specification |
|--------|----------------|
| **Input** | None. |
| **Output** | JSON. Required fields: `fsm_state` (string, e.g. IDLE, BASELINE, MEASUREMENT, COMPLETED, FAILED), `mode` (IDLE | RUNNING), `baseline_status` (VALID | INVALID | UNKNOWN), `pm25` (float, current reading), `timestamp` (float, Unix), `run_id` (string | null), `config_hash` (string, optional), `config_timestamp` (float, optional). |
| **Side effects** | None. |
| **Disk** | Read-only. |

**Example (minimal):**
```json
{
  "fsm_state": "BASELINE",
  "mode": "RUNNING",
  "baseline_status": "VALID",
  "pm25": 12.3,
  "timestamp": 1706789012.456,
  "run_id": "20250201_120000",
  "config_hash": "a1b2c3",
  "config_timestamp": 1706788900.0
}
```

---

## 3. Run Lifecycle

### POST /run/start

**Purpose:** Start a new experiment. Pi generates `run_id` and persists the run.

| Aspect | Specification |
|--------|----------------|
| **Input** | JSON body. Required: `rock_type` (string). Optional: `notes` (string). Pi MAY accept additional fields (e.g. material label) but MUST NOT require Dashboard-specific fields. |
| **Output** | `200 OK`: `{"run_id": "<string>", "started_at": <float>, "message": "..."}`. On conflict (already running): `409 Conflict` with body `{"detail": "..."}`. On validation error: `422` with validation details. |
| **Side effects** | Create run directory under `runs/<run_id>/`; write `meta.json`; start FSM (e.g. BASELINE). |
| **Disk** | Writes: `runs/<run_id>/meta.json`, initial run state. |

### POST /run/stop

**Purpose:** Stop the current run. Idempotent if no run.

| Aspect | Specification |
|--------|----------------|
| **Input** | Optional JSON: `{"run_id": "<string>"}`. If omitted, Pi stops current run. |
| **Output** | `200 OK`: `{"run_id": "<string>", "stopped_at": <float>, "message": "..."}`. If no run: `200 OK` or `404` with clear message. |
| **Side effects** | Transition run to COMPLETED (or FAILED); finalize run folder (meta, raw.csv, etc.). |
| **Disk** | Writes: `runs/<run_id>/meta.json` (updated), `raw.csv` finalization, etc. |

### GET /run/current

**Purpose:** Current run summary (same as in `/state/current` but run-focused).

| Aspect | Specification |
|--------|----------------|
| **Input** | None. |
| **Output** | `200 OK`: If run active: `{"run_id": "<string>", "rock_type": "<string>", "phase": "<string>", "started_at": <float>, "notes": "<string>|null}`. If none: `{"run_id": null, "run": null}`. |
| **Side effects** | None. |
| **Disk** | Read-only. |

### GET /run/{id}/summary

**Purpose:** Summary for a specific run (current or past).

| Aspect | Specification |
|--------|----------------|
| **Input** | Path param: `id` = run_id. |
| **Output** | `200 OK`: Summary object (e.g. run_id, rock_type, phase, started_at, ended_at, samples_count, notes, paths to data). `404` if run_id unknown. |
| **Side effects** | None. |
| **Disk** | Read: `runs/<run_id>/meta.json` (and optionally aggregate stats). |

---

## 4. Configuration

### GET /config/current

**Purpose:** Active configuration and version (immutable identity).

| Aspect | Specification |
|--------|----------------|
| **Input** | None. |
| **Output** | `200 OK`: Body = active config object + `_meta`: `{"config_hash": "<string>", "config_timestamp": <float>}`. Config schema is Pi-defined (e.g. thresholds, timing, hardware params). |
| **Side effects** | None. |
| **Disk** | Read-only. |

### POST /config/validate

**Purpose:** Validate a candidate config without applying. Optional: apply endpoint separate.

| Aspect | Specification |
|--------|----------------|
| **Input** | JSON body: full candidate config (same schema as Pi expects for apply). |
| **Output** | `200 OK`: `{"valid": true}` or `{"valid": false, "errors": ["..."]}`. Does NOT change active config. |
| **Side effects** | None. |
| **Disk** | None. |

### PUT /config (or POST /config/apply)

**Purpose:** Apply and persist configuration. Pi validates; on success, persist and optionally reload.

| Aspect | Specification |
|--------|----------------|
| **Input** | JSON body: full config. Must include versioning (timestamp recommended). |
| **Output** | `200 OK`: `{"accepted": true, "config_hash": "<string>", "config_timestamp": <float>}`. `422`: validation failed, body with errors. |
| **Side effects** | Write config to disk (e.g. `config/current.json`); update in-memory config; next `/state/current` reflects new `config_hash`. |
| **Disk** | Writes: `config/current.json` (or equivalent). Config versions immutable (timestamp + hash). |

---

## 5. Feedback

### POST /feedback/submit

**Purpose:** Persist operator feedback; link to run_id if active.

| Aspect | Specification |
|--------|----------------|
| **Input** | JSON body: `notes` (string), optional `label` (string), optional `flags` (object or array). Optional `run_id` (string); if omitted, Pi associates with current run if any. |
| **Output** | `200 OK`: `{"id": "<feedback_id>", "run_id": "<string>|null", "recorded_at": <float>}`. `400` if malformed. |
| **Side effects** | Append to run folder `runs/<run_id>/feedback.jsonl` or write `feedback_<ts>.json`; if no run, append to global feedback log (e.g. `logs/feedback.jsonl`) with `run_id: null`. |
| **Disk** | Writes: run folder or global feedback log. Must survive power loss (fsync or append-only). |

---

## 6. Optional / Future Endpoints

- **GET /run** — List run_ids (e.g. from `runs/` directory). Optional for MVP.
- **GET /logs** or **GET /run/{id}/logs** — Log tail. Optional.
- **GET /camera/last** or **POST /camera/capture** — If camera is exposed via Pi API. Design when needed.

---

## 7. Side Effects Summary (Disk)

| Endpoint | Reads | Writes |
|----------|--------|--------|
| GET /health | — | — |
| GET /state/current | state, config | — |
| POST /run/start | config | runs/<run_id>/meta.json, run state |
| POST /run/stop | current run | runs/<run_id>/ meta, raw.csv |
| GET /run/current | run state | — |
| GET /run/{id}/summary | runs/<id>/meta.json | — |
| GET /config/current | config file | — |
| POST /config/validate | — | — |
| PUT /config | — | config/current.json (or equivalent) |
| POST /feedback/submit | current run_id | runs/<id>/feedback.* or logs/feedback.* |

---

## 8. Timeouts and Retries (Client / Dashboard)

- **GET /health:** timeout 5s; no retry required for liveness.
- **GET /state/current:** timeout 10s; retry 1–2x with backoff for polling.
- **POST /run/start, POST /run/stop:** timeout 30s; retry 0 (user can retry from UI).
- **GET /run/current, GET /run/{id}/summary:** timeout 10s.
- **GET /config/current, POST /config/validate, PUT /config:** timeout 15s.
- **POST /feedback/submit:** timeout 10s; retry 1x on 5xx or network error.

---

*Pi API spec frozen for audit. Implement on Pi in `run_intellirock.py` or equivalent HTTP server.*
