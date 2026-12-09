# IntelliRock Dashboard Backend

FastAPI backend for the IntelliRock experimental state monitoring system.

## Features

- **Sensor Integration**: Reads PM2.5, temperature, humidity, pressure, and light sensors
- **Mock Sensors**: Automatically uses mock sensors when running on non-Pi hardware
- **Real-time Sampling**: Configurable sampling frequency (default 2 Hz)
- **Context Analysis**: Derives stability states from sensor data
- **Ring Buffer Storage**: Efficient in-memory storage for recent samples
- **RESTful API**: Clean JSON API for dashboard integration

## Quick Start

### Development (any platform)

```bash
# Make the script executable
chmod +x scripts/run_dev.sh

# Run the development server
./scripts/run_dev.sh
```

The server will start with mock sensors at http://localhost:8000

### Raspberry Pi (production)

```bash
# Make the script executable
chmod +x scripts/run_pi.sh

# Run the production server
./scripts/run_pi.sh
```

## API Endpoints

### Health

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Simple health check |
| `/api/health/detailed` | GET | Detailed subsystem status |

### Context

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/context/current` | GET | Current environmental context state |

**Response:**
```json
{
  "environment": {
    "temperature": {"value": 22.5, "unit": "C", "status": "STABLE"},
    "humidity": {"value": 45.0, "unit": "%", "status": "STABLE"},
    "pressure": {"value": 1013.25, "unit": "hPa", "status": "STABLE", "optional": true}
  },
  "light": {
    "lux": {"value": 350.0, "unit": "lux"},
    "delta_lux": {"value": 5.0, "unit": "lux"},
    "window_seconds": 10,
    "status": "CONSISTENT"
  },
  "integrity": "VALID",
  "timestamp": 1704067200.0
}
```

### PM Sensor

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/pm/current` | GET | Current PM2.5 reading |
| `/api/pm/history` | GET | PM2.5 history (query: window_seconds) |

**Response:**
```json
{
  "pm25": {"value": 15.5, "unit": "ug/m3"},
  "timestamp": 1704067200.0
}
```

### System

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/system/state` | GET | Current system mode and baseline status |
| `/api/system/stats` | GET | Detailed system statistics |
| `/api/system/mode/{mode}` | POST | Set system mode (IDLE/RUNNING) |

**Response:**
```json
{
  "mode": "IDLE",
  "baseline": "UNKNOWN",
  "timestamp": 1704067200.0
}
```

### Experiments

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/experiments` | GET | List all experiments |
| `/api/experiments` | POST | Create new experiment |
| `/api/experiments/current` | GET | Get current running experiment |
| `/api/experiments/{id}/stop` | POST | Stop an experiment |

### Material (Vision Side-Valve)

The Vision Side-Valve provides material classification and consistency checking **without** overriding PM QC ACCEPT/REJECT decisions. It only adds MATCH/MISMATCH/UNKNOWN flags.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/material/current` | GET | Current material context with consistency status |
| `/api/material/priors` | GET | List all supported materials with priors |
| `/api/material/library/stats` | GET | Database statistics (evidence levels, counts) |
| `/api/material/override` | POST | Set temporary material override for testing |
| `/api/material/override` | GET | Get current override status |
| `/api/material/override` | DELETE | Clear material override |
| `/api/material/mode` | GET | Get current vision mode |
| `/api/material/references` | GET | List all references in the library |

**Response for `/api/material/current`:**
```json
{
  "material": {
    "label": "granite",
    "confidence": 0.85,
    "mode": "manual",
    "top3": [{"label": "granite", "confidence": 0.85}]
  },
  "prior": {
    "family": "silicate",
    "dust_tendency": "medium",
    "expected_pattern": "sustained elevation with periodic spikes",
    "statement": "Granite abrasion produces moderate respirable crystalline silica dust...",
    "evidence_level": "A",
    "refs": ["OSHA_SILICA_STD", "NIOSH_SILICA_CRITERIA"]
  },
  "consistency": {
    "status": "MATCH",
    "reason": "PM behavior consistent with medium dust material",
    "suggested_action": "Continue with measurement"
  },
  "library": {
    "seed_version": 1,
    "materials_count": 10,
    "priors_count": 20
  },
  "timestamp": 1704067200.0
}
```

## Material Database Setup

The Vision Side-Valve uses an SQLite database for material priors. Initialize it before first use:

```bash
# Initialize the material database from seed files
python scripts/init_material_db.py

# Force rebuild (if seed files were updated)
python scripts/init_material_db.py --force
```

The database includes:
- **10 materials**: granite, basalt, sandstone, limestone, shale, marble, quartzite, slate, gneiss, concrete
- **20 priors**: Evidence-graded (A/B/C) dust behavior expectations
- **17 references**: OSHA, NIOSH, HSE, EPA, and peer-reviewed sources

## Run-Level Material Context Logging

When an experiment run is finalized (via `ExperimentLogger.close()`), the system automatically persists material context to the run metadata. This is **additive** and does **not** modify PM QC ACCEPT/REJECT logic.

### What Gets Logged

Each completed run's `metadata.json` includes a `material_context` object:

```json
{
  "run_id": "granite_20240115_143052_abc123",
  "started_at": 1705329052.123,
  "completed_at": 1705329352.456,
  "version": "1.0.0",
  "material_context": {
    "vision": {
      "mode": "manual",
      "top1_label": "granite",
      "top1_confidence": 0.85,
      "top3": [{"label": "granite", "confidence": 0.85}],
      "model_version": null
    },
    "material": {
      "label": "granite",
      "prior_id": "granite_abrasion_dust",
      "family": "silicate",
      "dust_tendency": "medium",
      "evidence_level": "A"
    },
    "consistency": {
      "status": "UNKNOWN",
      "reason": "No valid window for comparison",
      "suggested_action": "Collect a valid baseline/window first"
    },
    "library": {
      "seed_version": 1
    }
  }
}
```

### Run Summary CSV

A `run_summary.csv` is maintained in the runs directory with minimal columns for quick analysis:

| Column | Description |
|--------|-------------|
| `run_id` | Unique run identifier |
| `started_at` | Unix timestamp |
| `completed_at` | Unix timestamp |
| `duration_seconds` | Run duration |
| `material_label` | Classified material |
| `evidence_level` | A/B/C evidence grade |
| `consistency_status` | MATCH/MISMATCH/UNKNOWN |

### Key Guarantees

- **Non-invasive**: Does NOT modify PM QC ACCEPT/REJECT decisions
- **Backward compatible**: Existing metadata fields are preserved
- **Additive only**: Past runs are not retroactively modified
- **Graceful degradation**: If collection fails, run still completes

## Testing Without Photos

Set `VISION_MODE=manual` to test the Vision Side-Valve without actual photo classification:

```bash
# In .env or environment
VISION_MODE=manual
VISION_MANUAL_LABEL=granite
VISION_CONFIDENCE=0.85
```

Or use `VISION_MODE=mock` for deterministic test data.

### Real Vision Inference

Real vision inference can be enabled by implementing the provider interface in `app/services/material/vision_provider.py`. The `RealVisionProvider` class is currently a safe stub that:

- Returns `label=null`, `confidence=null` with `mode="real"`
- Does NOT crash or raise exceptions
- Results in `consistency.status=UNKNOWN` with reason "Real vision inference not enabled in this deployment"

To implement real inference:
1. Add image capture from the connected camera
2. Integrate a trained material classification model (e.g., TensorFlow, PyTorch)
3. Override `RealVisionProvider.classify()` to return actual predictions with top-3 labels and confidences

The API response schema remains identical regardless of mode (manual/mock/real).

### Example curl commands

```bash
# Get current material context
curl http://localhost:8000/api/material/current

# Get all supported materials
curl http://localhost:8000/api/material/priors

# Get library statistics
curl http://localhost:8000/api/material/library/stats

# Set a temporary override
curl -X POST http://localhost:8000/api/material/override \
  -H "Content-Type: application/json" \
  -d '{"label": "limestone", "confidence": 0.9}'

# Clear override
curl -X DELETE http://localhost:8000/api/material/override

# Get current mode
curl http://localhost:8000/api/material/mode
```

## Configuration

Copy `.env.example` to `.env` and modify as needed:

```bash
cp .env.example .env
```

Key settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `SAMPLING_FREQUENCY_HZ` | 2.0 | Sensor sampling rate |
| `RING_BUFFER_SIZE` | 600 | Max samples in memory (5 min at 2 Hz) |
| `ENV_STABILITY_WINDOW_SECONDS` | 30 | Window for environment stability |
| `LIGHT_STABILITY_WINDOW_SECONDS` | 10 | Window for light stability |
| `FORCE_MOCK_SENSORS` | false | Force mock sensors on Pi |
| `MATERIAL_DB_PATH` | app/storage/materials/materials.db | SQLite database path |
| `MATERIAL_SEED_VERSION` | 1 | Bump to force DB rebuild |
| `VISION_MODE` | manual | Vision mode: manual, mock, or real |
| `VISION_MANUAL_LABEL` | granite | Material label for manual mode |
| `VISION_CONFIDENCE` | 0.85 | Confidence for manual mode |
| `CONSISTENCY_MIN_CONF` | 0.60 | Min confidence for consistency check |
| `CONSISTENCY_DELTA_RATIO` | 0.15 | PM threshold ratio for medium/high dust |

## Context States

### Stability Status
- **STABLE**: Parameter within threshold during analysis window
- **UNSTABLE**: Parameter exceeded threshold

### Light Status
- **CONSISTENT**: Light level stable
- **SHIFT_DETECTED**: Significant light change detected

### Integrity
- **VALID**: All parameters stable, suitable for measurement
- **COMPROMISED**: One or more parameters unstable

## Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI application
│   ├── settings.py          # Configuration
│   ├── logging_config.py    # Logging setup
│   ├── api/
│   │   ├── deps.py          # Dependency injection
│   │   └── routers/         # API endpoints (health, context, pm, system, experiments, material)
│   ├── core/
│   │   ├── state_store.py   # Ring buffer storage
│   │   ├── scheduler.py     # Background sampling
│   │   ├── clock.py         # Time utilities
│   │   └── exceptions.py    # Custom exceptions
│   ├── domain/
│   │   ├── enums.py         # Status enumerations (incl. ConsistencyStatus, VisionMode)
│   │   ├── models.py        # Data models
│   │   └── schemas.py       # API schemas
│   ├── services/
│   │   ├── sensor_manager.py    # Sensor orchestration
│   │   ├── sensors/             # Sensor implementations
│   │   ├── analysis/            # Context analysis
│   │   ├── experiments/         # Experiment management
│   │   │   ├── experiment_manager.py  # Lifecycle management
│   │   │   ├── logger.py              # Run data logging
│   │   │   └── material_collector.py  # Material context collection
│   │   └── material/            # Vision Side-Valve services
│   │       ├── db.py            # SQLite database interface
│   │       ├── prior_library.py # High-level prior lookup
│   │       ├── vision_provider.py # Manual/mock/real classification
│   │       └── consistency.py   # Consistency checker
│   ├── storage/
│   │   └── materials/           # Material database and seeds
│   │       ├── materials.db     # SQLite database (generated)
│   │       ├── material_priors_seed.json
│   │       ├── references_seed.json
│   │       └── seed_manifest.json
│   └── utils/                   # Helper utilities
├── tests/                       # Test suite (149 tests)
├── scripts/
│   ├── run_dev.sh
│   ├── run_pi.sh
│   └── init_material_db.py  # Initialize material database
├── requirements.txt
└── README.md
```

## Testing

```bash
# Activate virtual environment
source venv/bin/activate

# Run tests
pytest tests/ -v
```

## API Documentation

When the server is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Hardware Requirements (Raspberry Pi)

- PMS5003 PM2.5 sensor (UART)
- BME280 temperature/humidity/pressure sensor (I2C)
- TSL2591 light sensor (I2C)

Enable I2C and UART in raspi-config before running on Raspberry Pi.
