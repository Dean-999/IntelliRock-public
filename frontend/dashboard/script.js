/**
 * Dashboard script: all live indicators (FSM, PM, baseline, alarm) from backend API only.
 * Backend proxies Pi in two-node mode. No polling of local files (e.g. runtime_status.json).
 * Sampling: state poll 1–2 s (STATE_POLL_INTERVAL_MS); optional health 30 s.
 * Per-request timeouts: state 10 s, context/material 10 s, health 5 s.
 */
// State management
const state = {
    servo: {
        state: 'READY', // READY, MOVING_FORWARD, MOVING_BACKWARD, STOPPED
        timeout: null,
        progressInterval: null,
        startTime: null,
        duration: 1000, // Time needed for 1cm movement (1 second)
        progress: 0,
        position: 0 // Current position (cm)
    },
    logs: {
        hasError: false
    },
    system: {
        connected: false, // Set true when first backend state poll succeeds
        mode: 'Idle',
        pmValue: null
    },
    // Context state from backend API - single source of truth
    context: {
        available: false, // Whether backend is reachable
        data: null,       // Raw API response
        lastUpdate: null  // Last successful update timestamp
    },
    // Material state from backend API
    material: {
        available: false,   // Whether backend is reachable
        data: null,         // Raw API response
        priors: [],         // List of available materials for dropdown
        lastUpdate: null    // Last successful update timestamp
    },
    estopActive: false
};

// Backend API configuration (all live data from backend; backend proxies Pi in two-node mode)
const BACKEND_BASE = 'http://localhost:8001';
const CONTEXT_API_URL = `${BACKEND_BASE}/api/context/current`;
const MATERIAL_API_BASE = `${BACKEND_BASE}/api/material`;
const MATERIAL_CURRENT_URL = `${MATERIAL_API_BASE}/current`;
const MATERIAL_PRIORS_URL = `${MATERIAL_API_BASE}/priors`;
const MATERIAL_OVERRIDE_URL = `${MATERIAL_API_BASE}/override`;

// Sampling: state poll 1–2 s; health poll 30 s (optional). Per-request timeouts: state 10 s, health 5 s.
const STATE_POLL_INTERVAL_MS = 1500;
const STATE_REQUEST_TIMEOUT_MS = 10000;
const HEALTH_POLL_INTERVAL_MS = 30000;
const HEALTH_REQUEST_TIMEOUT_MS = 5000;
const CONTEXT_POLL_INTERVAL_MS = 1000;
const CONTEXT_REQUEST_TIMEOUT_MS = 10000;
const MATERIAL_POLL_INTERVAL_MS = 1000;
const MATERIAL_REQUEST_TIMEOUT_MS = 10000;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    window.scrollTo(0, 0);
    initializeNavigation();
    initializeServoControls();
    initializeEmergencyStop();
    initializeLiveStatePolling(); // Backend-only: /api/system/state + /api/pm/current; 10s timeout; 1–2s interval
    initializeContextPolling();
    initializeMaterialModule();
    updateUI();
    updateServoPosition();
    addLog('System initialized', 'info');
});

/**
 * Fetch with AbortController timeout. Rejects on timeout or non-ok response.
 * @param {string} url
 * @param {number} timeoutMs
 * @returns {Promise<Response>}
 */
function fetchWithTimeout(url, timeoutMs) {
    const controller = new AbortController();
    const id = setTimeout(() => controller.abort(), timeoutMs);
    return fetch(url, { signal: controller.signal })
        .then((r) => {
            clearTimeout(id);
            return r;
        })
        .catch((e) => {
            clearTimeout(id);
            throw e;
        });
}

/**
 * Live state polling: backend /api/system/state and /api/pm/current only (no local files).
 * On success: update FSM, PM, baseline, connection. On timeout or 503: show Disconnected, disable actions.
 */
function initializeLiveStatePolling() {
    async function poll() {
        try {
            const [stateRes, pmRes] = await Promise.all([
                fetchWithTimeout(`${BACKEND_BASE}/api/system/state`, STATE_REQUEST_TIMEOUT_MS),
                fetchWithTimeout(`${BACKEND_BASE}/api/pm/current`, STATE_REQUEST_TIMEOUT_MS),
            ]);
            if (!stateRes.ok || !pmRes.ok) {
                setDisconnected();
                return;
            }
            const stateData = await stateRes.json().catch(() => ({}));
            const pmData = await pmRes.json().catch(() => ({}));
            if (stateData.pi_unreachable === true || pmData.pi_unreachable === true) {
                setDisconnected();
                return;
            }
            state.system.connected = true;
            state.system.mode = stateData.mode === 'RUNNING' ? 'Running' : 'Idle';
            state.system.pmValue = pmData.pm25?.value ?? null;
            updateAlarmFromBackend(stateData, pmData);
            updateStatusBar();
            updateServoDisabledFromConnection();
        } catch (e) {
            setDisconnected();
        }
    }
    poll();
    setInterval(poll, STATE_POLL_INTERVAL_MS);
}

function setDisconnected() {
    state.system.connected = false;
    state.system.pmValue = null;
    state.system.mode = 'Idle';
    updateAlarmDisconnected();
    updateStatusBar();
    updateServoDisabledFromConnection();
}

function updateAlarmFromBackend(systemState, pmData) {
    const alarmStateText = document.getElementById('alarm-state-text');
    const alarmLed = document.getElementById('alarm-led');
    const alarmBadge = document.getElementById('alarm-badge');
    const alarmPm25 = document.getElementById('alarm-pm25');
    const alarmThresholds = document.getElementById('alarm-thresholds');
    const alarmVision = document.getElementById('alarm-vision');
    const alarmReason = document.getElementById('alarm-reason');
    if (!alarmBadge) return;
    const pm25 = pmData.pm25?.value ?? null;
    const baseline = systemState.baseline || 'UNKNOWN';
    alarmPm25.textContent = pm25 != null ? pm25.toFixed(1) : '--';
    alarmThresholds.textContent = '-- / --';
    alarmVision.textContent = '--';
    alarmReason.textContent = baseline === 'VALID' ? 'Baseline valid' : baseline === 'INVALID' ? 'Baseline invalid' : 'Waiting for baseline';
    const safe = systemState.mode !== 'RUNNING' || (pm25 != null && pm25 < 35);
    const stateStr = safe ? 'SAFE' : 'CAUTION';
    alarmBadge.textContent = stateStr;
    alarmBadge.className = `alarm-main-status ${stateStr.toLowerCase()}`;
    if (alarmStateText) alarmStateText.textContent = stateStr;
    alarmLed.className = stateStr === 'SAFE' ? 'status-dot green' : 'status-dot yellow';
    if (stateStr === 'CAUTION') {
        alarmLed.style.backgroundColor = '#f59e0b';
        alarmLed.style.color = '#f59e0b';
    } else {
        alarmLed.style.backgroundColor = '';
        alarmLed.style.color = '';
    }
}

function updateAlarmDisconnected() {
    const alarmStateText = document.getElementById('alarm-state-text');
    const alarmLed = document.getElementById('alarm-led');
    const alarmBadge = document.getElementById('alarm-badge');
    const alarmPm25 = document.getElementById('alarm-pm25');
    const alarmThresholds = document.getElementById('alarm-thresholds');
    const alarmVision = document.getElementById('alarm-vision');
    const alarmReason = document.getElementById('alarm-reason');
    if (!alarmBadge) return;
    alarmBadge.textContent = 'Disconnected';
    alarmBadge.className = 'alarm-main-status safe';
    if (alarmStateText) alarmStateText.textContent = 'Disconnected';
    alarmLed.className = 'status-dot gray';
    alarmLed.style.backgroundColor = '';
    alarmLed.style.color = '';
    if (alarmPm25) alarmPm25.textContent = '--';
    if (alarmThresholds) alarmThresholds.textContent = '-- / --';
    if (alarmVision) alarmVision.textContent = '--';
    if (alarmReason) alarmReason.textContent = 'Pi unreachable or request timed out.';
}

function updateServoDisabledFromConnection() {
    const forwardBtn = document.getElementById('servo-forward');
    const backwardBtn = document.getElementById('servo-backward');
    if (forwardBtn) forwardBtn.disabled = !state.system.connected || state.estopActive || state.servo.state !== 'READY';
    if (backwardBtn) backwardBtn.disabled = !state.system.connected || state.estopActive || state.servo.state !== 'READY';
}

// ============================================================
// Environmental & Optical Context Module
// Fetches from backend API - single source of truth
// ============================================================

/**
 * Context API polling: backend only, 10 s per-request timeout.
 * Sampling: poll interval 1 s (CONTEXT_POLL_INTERVAL_MS).
 */
function initializeContextPolling() {
    fetchContextData();
    setInterval(fetchContextData, CONTEXT_POLL_INTERVAL_MS);
}

async function fetchContextData() {
    try {
        const response = await fetchWithTimeout(CONTEXT_API_URL, CONTEXT_REQUEST_TIMEOUT_MS);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.context.available = true;
        state.context.data = data;
        state.context.lastUpdate = Date.now();
        renderContextModule(data);
    } catch (error) {
        state.context.available = false;
        state.context.data = null;
        renderContextModuleUnavailable();
    }
}

/**
 * Map API data to display values
 * @param {object} data - Raw API response
 * @returns {object} Mapped display values
 */
function mapContextDataToDisplay(data) {
    return {
        environment: {
            temperature: {
                value: `${data.environment.temperature.value.toFixed(1)} °C`,
                status: data.environment.temperature.status
            },
            humidity: {
                value: `${data.environment.humidity.value.toFixed(1)} %`,
                status: data.environment.humidity.status
            },
            pressure: {
                value: data.environment.pressure.value !== null 
                    ? `${data.environment.pressure.value.toFixed(1)} hPa` 
                    : '--',
                status: data.environment.pressure.status,
                isOptional: data.environment.pressure.optional === true
            }
        },
        light: {
            lux: `${data.light.lux.value.toFixed(0)} lux`,
            deltaLux: `Δ ${Math.abs(data.light.delta_lux.value).toFixed(1)} lux / ${data.light.window_seconds}s`,
            status: data.light.status
        },
        integrity: data.integrity
    };
}

/**
 * Render the context module with API data
 * @param {object} data - Raw API response
 */
function renderContextModule(data) {
    const display = mapContextDataToDisplay(data);
    
    // Get DOM elements
    const tempValue = document.getElementById('context-temp-value');
    const tempState = document.getElementById('context-temp-state');
    const humidityValue = document.getElementById('context-humidity-value');
    const humidityState = document.getElementById('context-humidity-state');
    const pressureValue = document.getElementById('context-pressure-value');
    const pressureState = document.getElementById('context-pressure-state');
    const pressureRow = document.querySelector('.context-row-secondary');
    const lightValue = document.getElementById('context-light-value');
    const lightDelta = document.getElementById('context-light-delta');
    const lightStatus = document.getElementById('context-light-status');
    const integritySummary = document.getElementById('context-integrity-summary');
    const integrityStatus = document.getElementById('context-integrity-status');
    const integrityDot = document.getElementById('context-integrity-dot');
    
    if (!tempValue) return; // DOM not ready
    
    // Update Environmental Parameters
    tempValue.textContent = display.environment.temperature.value;
    updateStatusBadge(tempState, display.environment.temperature.status);
    
    humidityValue.textContent = display.environment.humidity.value;
    updateStatusBadge(humidityState, display.environment.humidity.status);
    
    pressureValue.textContent = display.environment.pressure.value;
    updateStatusBadge(pressureState, display.environment.pressure.status);
    // If pressure is optional, it's already styled as secondary via CSS
    
    // Update Optical Parameters
    lightValue.textContent = display.light.lux;
    lightDelta.textContent = display.light.deltaLux;
    updateLightStatusBadge(lightStatus, display.light.status);
    
    // Update Context Integrity Summary
    const isValid = display.integrity === 'VALID';
    integritySummary.textContent = display.integrity;
    integrityStatus.textContent = display.integrity;
    
    if (isValid) {
        integritySummary.className = 'context-integrity-value';
        integritySummary.style.color = ''; // Reset any inline color
        integrityDot.className = 'status-dot green';
        integrityDot.style.backgroundColor = '';
        integrityDot.style.color = '';
    } else {
        integritySummary.className = 'context-integrity-value compromised';
        integritySummary.style.color = ''; // Use CSS class color
        integrityDot.className = 'status-dot yellow';
        integrityDot.style.backgroundColor = '#f59e0b';
        integrityDot.style.color = '#f59e0b';
    }
}

/**
 * Update a status badge element (STABLE/UNSTABLE)
 */
function updateStatusBadge(element, status) {
    if (!element) return;
    
    element.textContent = status;
    
    if (status === 'STABLE') {
        element.style.color = '#10b981'; // Green
    } else if (status === 'UNSTABLE') {
        element.style.color = '#f59e0b'; // Orange
    } else {
        element.style.color = '#9ca3af'; // Gray
    }
}

/**
 * Update light status badge (CONSISTENT/SHIFT_DETECTED)
 */
function updateLightStatusBadge(element, status) {
    if (!element) return;
    
    // Convert SHIFT_DETECTED to display format
    const displayStatus = status === 'SHIFT_DETECTED' ? 'SHIFT DETECTED' : status;
    element.textContent = displayStatus;
    
    if (status === 'CONSISTENT') {
        element.style.color = '#10b981'; // Green
    } else if (status === 'SHIFT_DETECTED') {
        element.style.color = '#f59e0b'; // Orange
    } else {
        element.style.color = '#9ca3af'; // Gray
    }
}

/**
 * Render the context module in unavailable/disabled state
 */
function renderContextModuleUnavailable() {
    const tempValue = document.getElementById('context-temp-value');
    const tempState = document.getElementById('context-temp-state');
    const humidityValue = document.getElementById('context-humidity-value');
    const humidityState = document.getElementById('context-humidity-state');
    const pressureValue = document.getElementById('context-pressure-value');
    const pressureState = document.getElementById('context-pressure-state');
    const lightValue = document.getElementById('context-light-value');
    const lightDelta = document.getElementById('context-light-delta');
    const lightStatus = document.getElementById('context-light-status');
    const integritySummary = document.getElementById('context-integrity-summary');
    const integrityStatus = document.getElementById('context-integrity-status');
    const integrityDot = document.getElementById('context-integrity-dot');
    
    if (!tempValue) return;
    
    // Set unavailable values
    const unavailableValue = '--';
    const unavailableStatus = 'UNAVAILABLE';
    const grayColor = '#6b7280';
    
    tempValue.textContent = unavailableValue;
    tempState.textContent = unavailableStatus;
    tempState.style.color = grayColor;
    
    humidityValue.textContent = unavailableValue;
    humidityState.textContent = unavailableStatus;
    humidityState.style.color = grayColor;
    
    pressureValue.textContent = unavailableValue;
    pressureState.textContent = unavailableStatus;
    pressureState.style.color = grayColor;
    
    lightValue.textContent = unavailableValue;
    lightDelta.textContent = unavailableValue;
    lightStatus.textContent = unavailableStatus;
    lightStatus.style.color = grayColor;
    
    integritySummary.textContent = 'UNAVAILABLE';
    integritySummary.className = 'context-integrity-value';
    integritySummary.style.color = grayColor;
    
    integrityStatus.textContent = 'UNAVAILABLE';
    integrityDot.className = 'status-dot gray';
    integrityDot.style.backgroundColor = '';
    integrityDot.style.color = '';
}

// Navigation functionality
function initializeNavigation() {
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            const page = item.dataset.page;

            // Only prevent default for the current page (dashboard)
            // This allows clicking dashboard link to refresh, but doesn't break navigation
            if (page === 'dashboard') {
                // Already on dashboard, just update active state
                e.preventDefault();
            navItems.forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');
                console.log('Staying on dashboard');
            } else {
                // Allow normal navigation to other pages
                // The browser will follow the href attribute
                console.log(`Navigating to ${page}`);
            }
        });
    });
}

// Servo system control (forward/backward actuator)
function initializeServoControls() {
    const forwardBtn = document.getElementById('servo-forward');
    const backwardBtn = document.getElementById('servo-backward');

    forwardBtn.addEventListener('click', () => {
        if (state.servo.state !== 'READY' || state.estopActive) return;

        // Clear previous timeout and progress updates
        if (state.servo.timeout) {
            clearTimeout(state.servo.timeout);
        }
        if (state.servo.progressInterval) {
            clearInterval(state.servo.progressInterval);
        }

        // Start forward movement 1cm
        state.servo.state = 'MOVING_FORWARD';
        state.servo.duration = 1000; // Time needed for 1cm movement (1 second)
        state.servo.startTime = Date.now();
        state.servo.progress = 0;
        addLog(`Servo FORWARD 1cm (Position: ${state.servo.position} → ${state.servo.position + 1} cm)`, 'info');
        updateUI();

        // Start progress update timer
        state.servo.progressInterval = setInterval(() => {
            if (state.servo.state === 'MOVING_FORWARD' && state.servo.startTime) {
                const elapsed = Date.now() - state.servo.startTime;
                state.servo.progress = Math.min(100, (elapsed / state.servo.duration) * 100);
                updateServoProgress();
            } else {
                if (state.servo.progressInterval) {
                    clearInterval(state.servo.progressInterval);
                    state.servo.progressInterval = null;
                }
            }
        }, 16); // Approximately 60fps

        // After 1cm movement completes, update position and return to READY
        state.servo.timeout = setTimeout(() => {
            if (state.servo.state === 'MOVING_FORWARD' && !state.estopActive) {
                state.servo.position += 1; // Forward 1cm
                state.servo.state = 'READY';
                state.servo.progress = 100;
                updateServoProgress();
                updateServoPosition();
                setTimeout(() => {
                    state.servo.progress = 0;
                    state.servo.startTime = null;
                    updateServoProgress();
                }, 100);
            }
            state.servo.timeout = null;
            if (state.servo.progressInterval) {
                clearInterval(state.servo.progressInterval);
                state.servo.progressInterval = null;
            }
            updateUI();
        }, state.servo.duration);
    });

    backwardBtn.addEventListener('click', () => {
        if (state.servo.state !== 'READY' || state.estopActive) return;

        // Clear previous timeout and progress updates
        if (state.servo.timeout) {
            clearTimeout(state.servo.timeout);
        }
        if (state.servo.progressInterval) {
            clearInterval(state.servo.progressInterval);
        }

        // Start backward movement 1cm
        state.servo.state = 'MOVING_BACKWARD';
        state.servo.duration = 1000; // Time needed for 1cm movement (1 second)
        state.servo.startTime = Date.now();
        state.servo.progress = 0;
        addLog(`Servo BACKWARD 1cm (Position: ${state.servo.position} → ${state.servo.position - 1} cm)`, 'info');
        updateUI();

        // Start progress update timer
        state.servo.progressInterval = setInterval(() => {
            if (state.servo.state === 'MOVING_BACKWARD' && state.servo.startTime) {
                const elapsed = Date.now() - state.servo.startTime;
                state.servo.progress = Math.min(100, (elapsed / state.servo.duration) * 100);
                updateServoProgress();
            } else {
                if (state.servo.progressInterval) {
                    clearInterval(state.servo.progressInterval);
                    state.servo.progressInterval = null;
                }
            }
        }, 16); // Approximately 60fps

        // After 1cm movement completes, update position and return to READY
        state.servo.timeout = setTimeout(() => {
            if (state.servo.state === 'MOVING_BACKWARD' && !state.estopActive) {
                state.servo.position -= 1; // Backward 1cm
                state.servo.state = 'READY';
                state.servo.progress = 100;
                updateServoProgress();
                updateServoPosition();
                setTimeout(() => {
                    state.servo.progress = 0;
                    state.servo.startTime = null;
                    updateServoProgress();
                }, 100);
            }
            state.servo.timeout = null;
            if (state.servo.progressInterval) {
                clearInterval(state.servo.progressInterval);
                state.servo.progressInterval = null;
            }
            updateUI();
        }, state.servo.duration);
    });
}

// Emergency stop
function initializeEmergencyStop() {
    const emergencyStopBtns = document.querySelectorAll('.emergency-stop');

    emergencyStopBtns.forEach((button) => {
        button.addEventListener('click', () => {
            state.estopActive = true;

            // Stop servo
            if (state.servo.timeout) {
                clearTimeout(state.servo.timeout);
                state.servo.timeout = null;
            }
            if (state.servo.progressInterval) {
                clearInterval(state.servo.progressInterval);
                state.servo.progressInterval = null;
            }
            state.servo.state = 'STOPPED';
            state.servo.progress = 0;
            state.servo.startTime = null;
            // Note: Emergency stop does not update position, maintains current position

            // Update system mode
            state.system.mode = 'Error';

            addLog('EMERGENCY STOP', 'error');
            updateUI();

            // Allow operations again after 5 seconds
            setTimeout(() => {
                state.estopActive = false;
                state.system.mode = 'Idle';
                addLog('System ready', 'info');
                updateUI();
            }, 5000);
        });
    });
}

// Update UI
function updateUI() {
    updateServoStatus();
    updateStatusBar();
    // Note: Context module is updated via API polling, not here
}

// Update servo system status
function updateServoStatus() {
    const led = document.getElementById('servo-led');
    const statusText = document.getElementById('servo-status');
    const stateIndicator = document.getElementById('servo-state-indicator');

    if (led && statusText && stateIndicator) {
        if (state.servo.state === 'MOVING_FORWARD') {
            led.className = 'status-dot green';
            statusText.textContent = 'MOVING FORWARD';
            stateIndicator.textContent = 'MOVING FORWARD';
            stateIndicator.className = 'servo-state-indicator moving-forward';
        } else if (state.servo.state === 'MOVING_BACKWARD') {
            led.className = 'status-dot green';
            statusText.textContent = 'MOVING BACKWARD';
            stateIndicator.textContent = 'MOVING BACKWARD';
            stateIndicator.className = 'servo-state-indicator moving-backward';
        } else if (state.servo.state === 'STOPPED') {
            led.className = 'status-dot red';
            statusText.textContent = 'STOPPED';
            stateIndicator.textContent = 'STOPPED';
            stateIndicator.className = 'servo-state-indicator stopped';
        } else {
            led.className = 'status-dot green';
            statusText.textContent = 'READY';
            stateIndicator.textContent = 'READY';
            stateIndicator.className = 'servo-state-indicator active-ready';
        }
    }

    const forwardBtn = document.getElementById('servo-forward');
    const backwardBtn = document.getElementById('servo-backward');
    if (forwardBtn && backwardBtn) {
        forwardBtn.disabled = !state.system.connected || state.estopActive || state.servo.state !== 'READY';
        backwardBtn.disabled = !state.system.connected || state.estopActive || state.servo.state !== 'READY';
    }
    updateServoProgress();
    updateServoPosition();
}

function updateServoProgress() {
    const progressBar = document.getElementById('servo-progress-bar');
    const progressValue = document.getElementById('servo-progress-value');

    if (progressBar && progressValue) {
        const progress = state.servo.state === 'MOVING_FORWARD' || state.servo.state === 'MOVING_BACKWARD'
            ? state.servo.progress
            : 0;

        progressBar.style.width = `${progress}%`;
        progressValue.textContent = `${Math.round(progress)}%`;
    }
}

function updateServoPosition() {
    const positionElement = document.getElementById('servo-position');
    if (positionElement) {
        positionElement.textContent = `Position: ${state.servo.position} cm`;
    }
}

// Update status bar: connection and live state from backend only; show Disconnected when Pi unreachable or timeout
function updateStatusBar() {
    const connectionStatus = document.getElementById('connection-status');
    const connectionDot = document.getElementById('connection-status-dot');
    const systemMode = document.getElementById('system-mode');
    const systemModeDot = document.getElementById('system-mode-dot');
    const keySensor = document.getElementById('key-sensor');
    const keySensorDot = document.getElementById('key-sensor-dot');
    const pmValue = document.getElementById('pm-value');

    if (connectionStatus && connectionDot) {
        if (state.system.connected) {
            connectionStatus.textContent = 'Connected';
            connectionDot.className = 'status-dot green';
        } else {
            connectionStatus.textContent = 'Disconnected';
            connectionDot.className = 'status-dot red';
        }
    }

    if (systemMode && systemModeDot) {
        if (!state.system.connected) {
            systemMode.textContent = 'Disconnected';
            systemModeDot.className = 'status-dot red';
        } else {
            systemMode.textContent = state.system.mode;
            if (state.system.mode === 'Running') {
                systemModeDot.className = 'status-dot green';
            } else if (state.system.mode === 'Error') {
                systemModeDot.className = 'status-dot red';
            } else {
                systemModeDot.className = 'status-dot gray';
            }
        }
    }

    if (keySensor && keySensorDot && pmValue) {
        if (!state.system.connected) {
            pmValue.textContent = '';
            keySensorDot.className = 'status-dot gray';
        } else if (state.system.pmValue !== null) {
            pmValue.textContent = ` (${state.system.pmValue})`;
            keySensorDot.className = 'status-dot green';
        } else {
            pmValue.textContent = '';
            keySensorDot.className = 'status-dot gray';
        }
    }
    updateServoDisabledFromConnection();
}

// Note: Context module is now updated via API polling (initializeContextPolling)
// The old local computation has been removed - backend is the single source of truth

// ============================================================
// Material Context (Vision Side Valve) Module
// Fetches from backend API
// ============================================================

/**
 * Material module: backend only, 10 s per-request timeout.
 * Sampling: poll interval 1 s (MATERIAL_POLL_INTERVAL_MS).
 */
function initializeMaterialModule() {
    fetchMaterialPriors();
    fetchMaterialData();
    setInterval(fetchMaterialData, MATERIAL_POLL_INTERVAL_MS);
    initializeMaterialOverrideControls();
}

/** Fallback material list when backend is unavailable (~20 common materials). */
const DEFAULT_MATERIAL_OPTIONS = [
    { id: 'granite', display_name: 'Granite' },
    { id: 'basalt', display_name: 'Basalt' },
    { id: 'sandstone', display_name: 'Sandstone' },
    { id: 'limestone', display_name: 'Limestone' },
    { id: 'shale', display_name: 'Shale' },
    { id: 'marble', display_name: 'Marble' },
    { id: 'quartzite', display_name: 'Quartzite' },
    { id: 'slate', display_name: 'Slate' },
    { id: 'gneiss', display_name: 'Gneiss' },
    { id: 'concrete', display_name: 'Concrete / Engineered Stone' },
    { id: 'iron_ore', display_name: 'Iron Ore' },
    { id: 'copper_ore', display_name: 'Copper Ore' },
    { id: 'bauxite', display_name: 'Bauxite' },
    { id: 'coal', display_name: 'Coal' },
    { id: 'gold_ore', display_name: 'Gold Ore' },
    { id: 'lead_zinc_ore', display_name: 'Lead-Zinc Ore' },
    { id: 'manganese_ore', display_name: 'Manganese Ore' },
    { id: 'dolomite', display_name: 'Dolomite' },
    { id: 'gypsum', display_name: 'Gypsum' },
    { id: 'phosphate_rock', display_name: 'Phosphate Rock' },
    { id: 'feldspar', display_name: 'Feldspar' },
    { id: 'talc', display_name: 'Talc' }
];

async function fetchMaterialPriors() {
    try {
        const response = await fetchWithTimeout(MATERIAL_PRIORS_URL, MATERIAL_REQUEST_TIMEOUT_MS);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        const apiMaterials = data.materials || [];
        state.material.priors = apiMaterials;
        const merged = mergeMaterialOptions(apiMaterials, DEFAULT_MATERIAL_OPTIONS);
        populateMaterialDropdown(merged);
    } catch (error) {
        state.material.priors = [];
        populateMaterialDropdown(DEFAULT_MATERIAL_OPTIONS);
    }
}

function mergeMaterialOptions(apiMaterials, defaultOptions) {
    const byId = new Map();
    defaultOptions.forEach(m => byId.set(m.id, { id: m.id, display_name: m.display_name }));
    apiMaterials.forEach(m => byId.set(m.id, { id: m.id, display_name: m.display_name || m.id }));
    return Array.from(byId.values()).sort((a, b) => a.display_name.localeCompare(b.display_name));
}

/**
 * Populate the material override dropdown
 */
function populateMaterialDropdown(materials) {
    const select = document.getElementById('material-override-select');
    if (!select) return;
    
    // Clear existing options except the first placeholder
    while (select.options.length > 1) {
        select.remove(1);
    }
    
    // Add material options
    materials.forEach(mat => {
        const option = document.createElement('option');
        option.value = mat.id;
        option.textContent = mat.display_name;
        select.appendChild(option);
    });
}

async function fetchMaterialData() {
    try {
        const response = await fetchWithTimeout(MATERIAL_CURRENT_URL, MATERIAL_REQUEST_TIMEOUT_MS);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        state.material.available = true;
        state.material.data = data;
        state.material.lastUpdate = Date.now();
        renderMaterialModule(data);
    } catch (error) {
        state.material.available = false;
        state.material.data = null;
        renderMaterialModuleUnavailable();
    }
}

/**
 * Render the material module with API data
 */
function renderMaterialModule(data) {
    // Get DOM elements
    const statusDot = document.getElementById('material-status-dot');
    const consistencyStatus = document.getElementById('material-consistency-status');
    const labelEl = document.getElementById('material-label');
    const confidenceEl = document.getElementById('material-confidence');
    const modeEl = document.getElementById('material-mode');
    const familyEl = document.getElementById('material-family');
    const dustTendencyEl = document.getElementById('material-dust-tendency');
    const patternEl = document.getElementById('material-pattern');
    const evidenceEl = document.getElementById('material-evidence');
    const refsEl = document.getElementById('material-refs');
    const consistencyBadge = document.getElementById('material-consistency-badge');
    const consistencyReason = document.getElementById('material-consistency-reason');
    const consistencyAction = document.getElementById('material-consistency-action');
    
    if (!labelEl) return; // DOM not ready
    
    // Material Classification
    labelEl.textContent = data.material?.label || '--';
    const confPercent = data.material?.confidence 
        ? `${(data.material.confidence * 100).toFixed(0)}%` 
        : '--%';
    confidenceEl.textContent = confPercent;
    modeEl.textContent = data.material?.mode || '--';
    
    // Prior Information
    if (data.prior) {
        familyEl.textContent = data.prior.family || '--';
        dustTendencyEl.textContent = data.prior.dust_tendency || '--';
        patternEl.textContent = data.prior.expected_pattern || '--';
        
        // Evidence level badge
        const evLevel = data.prior.evidence_level || '--';
        evidenceEl.textContent = evLevel;
        evidenceEl.className = `evidence-badge evidence-${evLevel.toLowerCase()}`;
        
        // References (show up to 3)
        const refs = data.prior.refs || [];
        const refsDisplay = refs.slice(0, 3).join(', ') || '--';
        refsEl.textContent = refsDisplay;
        if (refs.length > 3) {
            refsEl.textContent += ` (+${refs.length - 3} more)`;
        }
    } else {
        familyEl.textContent = '--';
        dustTendencyEl.textContent = '--';
        patternEl.textContent = '--';
        evidenceEl.textContent = '--';
        evidenceEl.className = 'evidence-badge';
        refsEl.textContent = '--';
    }
    
    // Consistency Check
    const consistency = data.consistency || {};
    const status = consistency.status || 'UNKNOWN';
    
    consistencyBadge.textContent = status;
    consistencyBadge.className = `material-consistency-badge ${status.toLowerCase()}`;
    
    consistencyStatus.textContent = status;
    
    // Update status dot color based on consistency
    updateMaterialStatusDot(statusDot, status);
    
    consistencyReason.textContent = consistency.reason || '--';
    consistencyAction.textContent = consistency.suggested_action || '--';
}

/**
 * Update the material status dot color
 */
function updateMaterialStatusDot(dot, status) {
    if (!dot) return;
    
    if (status === 'MATCH') {
        dot.className = 'status-dot green';
        dot.style.backgroundColor = '#10b981';
        dot.style.color = '#10b981';
    } else if (status === 'MISMATCH') {
        dot.className = 'status-dot yellow';
        dot.style.backgroundColor = '#f59e0b';
        dot.style.color = '#f59e0b';
    } else {
        dot.className = 'status-dot gray';
        dot.style.backgroundColor = '#9ca3af';
        dot.style.color = '#9ca3af';
    }
}

/**
 * Render material module in unavailable state
 */
function renderMaterialModuleUnavailable() {
    const grayColor = '#6b7280';
    const unavailable = '--';
    
    const elements = {
        'material-label': unavailable,
        'material-confidence': '--%',
        'material-mode': unavailable,
        'material-family': unavailable,
        'material-dust-tendency': unavailable,
        'material-pattern': unavailable,
        'material-refs': unavailable,
    };
    
    for (const [id, value] of Object.entries(elements)) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }
    
    const evidenceEl = document.getElementById('material-evidence');
    if (evidenceEl) {
        evidenceEl.textContent = '--';
        evidenceEl.className = 'evidence-badge';
    }
    
    const statusDot = document.getElementById('material-status-dot');
    if (statusDot) {
        statusDot.className = 'status-dot gray';
        statusDot.style.backgroundColor = '';
        statusDot.style.color = '';
    }
    
    const consistencyStatus = document.getElementById('material-consistency-status');
    if (consistencyStatus) consistencyStatus.textContent = 'UNAVAILABLE';
    
    const consistencyBadge = document.getElementById('material-consistency-badge');
    if (consistencyBadge) {
        consistencyBadge.textContent = 'UNAVAILABLE';
        consistencyBadge.className = 'material-consistency-badge unavailable';
    }
    
    const consistencyReason = document.getElementById('material-consistency-reason');
    if (consistencyReason) consistencyReason.textContent = 'Backend unavailable';
    
    const consistencyAction = document.getElementById('material-consistency-action');
    if (consistencyAction) consistencyAction.textContent = 'Check backend connection';
}

/**
 * Initialize material override controls
 */
function initializeMaterialOverrideControls() {
    const applyBtn = document.getElementById('material-apply-override');
    const clearBtn = document.getElementById('material-clear-override');
    
    if (applyBtn) {
        applyBtn.addEventListener('click', applyMaterialOverride);
    }
    
    if (clearBtn) {
        clearBtn.addEventListener('click', clearMaterialOverride);
    }
}

/**
 * Apply material override
 */
async function applyMaterialOverride() {
    const select = document.getElementById('material-override-select');
    const confidenceInput = document.getElementById('material-override-confidence');
    
    if (!select || !confidenceInput) return;
    
    const label = select.value;
    const confidence = parseFloat(confidenceInput.value);
    
    if (!label) {
        alert('Please select a material');
        return;
    }
    
    if (isNaN(confidence) || confidence < 0 || confidence > 1) {
        alert('Confidence must be between 0 and 1');
        return;
    }
    
    try {
        const response = await fetch(MATERIAL_OVERRIDE_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ label, confidence }),
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || `HTTP ${response.status}`);
        }
        
        addLog(`Material override applied: ${label} (${(confidence * 100).toFixed(0)}%)`, 'info');
        
        // Refresh data immediately
        fetchMaterialData();
        
    } catch (error) {
        console.error('Override error:', error);
        alert(`Failed to apply override: ${error.message}`);
    }
}

/**
 * Clear material override
 */
async function clearMaterialOverride() {
    try {
        const response = await fetch(MATERIAL_OVERRIDE_URL, {
            method: 'DELETE',
        });
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        addLog('Material override cleared', 'info');
        
        // Refresh data immediately
        fetchMaterialData();
        
    } catch (error) {
        console.error('Clear override error:', error);
        alert('Failed to clear override');
    }
}

// Add log entry (logs moved to feedback page, this function is kept for compatibility)
function addLog(message, level = 'info') {
    // Logs functionality has been moved to feedback page
    // This function is kept to prevent errors if called elsewhere
    console.log(`[${level.toUpperCase()}] ${message}`);
}
