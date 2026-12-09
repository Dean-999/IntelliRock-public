# IntelliRock

**A dual-threshold multi-sensor system for robust PM2.5 sampling during rock grinding.**

Rock grinding releases fine particulate matter (PM2.5). Low-cost PM2.5 sensors are
affordable and portable, but their readings suffer from warm-up drift, unstable
baselines and short non-grinding disturbances, so raw logs mix real abrasion signal
with invalid segments.

IntelliRock runs on a Raspberry Pi and does quality control **while the data is being
collected**. It keeps a PM2.5 window only when two conditions hold at the same time:

1. **Stable baseline**: the sensor has warmed up and the pre-grinding baseline is steady.
2. **Abrasion-consistent signal**: the particulate rise matches grinding, not a disturbance.

Runs that fail are kept, not discarded, with standardized failure codes and metadata,
so they can be traced and re-collected.

In the science-fair study, IntelliRock was evaluated on 6 rock types under 4 operating
conditions (34 runs); 24 runs produced QC-accepted scientific windows.

![System overview](docs/images/system_overview.png)

![Raw vs. QC-accepted comparison](docs/images/headline_qc_comparison.png)

## Repository layout

```
backend/    FastAPI service: sensor sampling, staged QC pipeline, experiment
            logging, material priors, manual hardware control (servo/LED/camera)
frontend/   Static operator screens: dashboard, configuration, feedback
runs/       Example runs (raw.csv + meta.json) and the analysis scripts
            that produce run_summary.csv and the figures below
docs/       Pi API spec, dashboard-to-Pi mapping, failure semantics, images
```

## Quick start

### Backend (works without a Pi: mock sensors are used automatically)

Requires Python 3.10+.

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # optional, defaults work
pytest -q                     # run the test suite
FORCE_MOCK_SENSORS=true uvicorn app.main:app --reload --port 8000
```

API docs are at http://localhost:8000/docs. On a Raspberry Pi, use
`backend/scripts/run_pi.sh`, which installs the sensor libraries (PMS5003, BME280,
TSL2591). See [backend/README.md](backend/README.md) and
[backend/HARDWARE_IMPLEMENTATION.md](backend/HARDWARE_IMPLEMENTATION.md).

### Frontend

The screens are plain HTML/CSS/JS. Serve the folder and open the dashboard:

```bash
cd frontend
python3 -m http.server 5500
# open http://localhost:5500/dashboard/
```

The dashboard talks to the backend at `BACKEND_BASE` in
[frontend/dashboard/script.js](frontend/dashboard/script.js) (default
`http://localhost:8001`). Either start the backend on port 8001, or edit that line.
In the two-node setup the dashboard backend proxies to the Pi via `PI_BASE_URL`
(see [docs/DASHBOARD_TO_PI_MAPPING.md](docs/DASHBOARD_TO_PI_MAPPING.md)).

### Analysis on the example runs

```bash
cd runs
pip install -r requirements.txt
python generate_summary.py    # rebuilds run_summary.csv from raw.csv + meta.json
python generate_figures.py    # writes figures/fig1..fig3
```

Each run folder holds `raw.csv` (2 Hz samples with a `phase` column:
`BASELINE` / `SCIENTIFIC` / ...) and `meta.json` (material, environment, QC outcome,
failure reason). `run_index.csv` lists all runs, including one failed run
(`baseline_not_pass`).

| PM2.5 time series | Baseline stability | Acceptance |
|---|---|---|
| ![](docs/images/fig1_pm25_time_series.png) | ![](docs/images/fig2_baseline_stability.png) | ![](docs/images/fig3_pm25_acceptance.png) |

## Hardware

- Raspberry Pi
- PMS5003 particulate sensor (PM2.5)
- BME280 (temperature, humidity, pressure)
- TSL2591 (light)
- Servo, LED and Pi camera for manual control through the API

## Documentation

- [docs/PI_API_SPEC.md](docs/PI_API_SPEC.md): Pi HTTP API
- [docs/DASHBOARD_TO_PI_MAPPING.md](docs/DASHBOARD_TO_PI_MAPPING.md): how dashboard calls map to the Pi
- [docs/FAILURE_SEMANTICS.md](docs/FAILURE_SEMANTICS.md): disconnects, reboots, abort vs. emergency stop

## License

[MIT](LICENSE)
