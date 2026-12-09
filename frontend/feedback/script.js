// Feedback Page JavaScript
// State management
const state = {
    camera: {
        lastImage: null,
        capturing: false
    },
    logs: {
        entries: [],
        hasError: false
    },
    history: {
        records: []
    },
    system: {
        connected: true,
        mode: 'Idle',
        pmValue: null
    }
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeStatusBar();
    initializeCamera();
    initializeLogs();
    initializeHistory();
    updateUI();
});

// Update status bar
function initializeStatusBar() {
    // Status bar update logic
    updateStatusBar();
}

function updateStatusBar() {
    const connectionStatus = document.getElementById('connection-status');
    const connectionDot = document.getElementById('connection-status-dot');
    const systemMode = document.getElementById('system-mode');
    const systemModeDot = document.getElementById('system-mode-dot');
    const keySensor = document.getElementById('key-sensor');
    const keySensorDot = document.getElementById('key-sensor-dot');
    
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
        systemMode.textContent = state.system.mode;
        if (state.system.mode === 'Running') {
            systemModeDot.className = 'status-dot green';
        } else if (state.system.mode === 'Error') {
            systemModeDot.className = 'status-dot red';
        } else {
            systemModeDot.className = 'status-dot gray';
        }
    }
    
    if (keySensor && keySensorDot) {
        if (state.system.pmValue !== null) {
            document.getElementById('pm-value').textContent = ` (${state.system.pmValue})`;
            keySensorDot.className = 'status-dot green';
        } else {
            document.getElementById('pm-value').textContent = '';
            keySensorDot.className = 'status-dot gray';
        }
    }
}

// Camera functionality
function initializeCamera() {
    const captureBtn = document.getElementById('camera-capture-btn');
    const previewContent = document.getElementById('camera-preview-content');
    const cameraInfo = document.getElementById('camera-info');
    const cameraLed = document.getElementById('camera-preview-led');
    
    if (captureBtn) {
        captureBtn.addEventListener('click', () => {
            if (state.camera.capturing) return;
            
            state.camera.capturing = true;
            captureBtn.disabled = true;
            cameraLed.className = 'status-dot green';
            
            // Simulate capture
            setTimeout(() => {
                state.camera.lastImage = new Date().toISOString();
                state.camera.capturing = false;
                captureBtn.disabled = false;
                cameraLed.className = 'status-dot green';
                
                if (previewContent) {
                    previewContent.innerHTML = '<div class="camera-preview-placeholder">Image captured</div>';
                }
                
                if (cameraInfo) {
                    cameraInfo.textContent = `Last capture: ${new Date().toLocaleString()}`;
                }
                
                addLog('Photo captured successfully', 'success');
                addHistory('Camera', 'Photo captured', new Date());
            }, 800);
        });
    }
}

// Logs functionality
function initializeLogs() {
    addLog('Feedback page loaded', 'info');
    updateLogsLED();
}

function addLog(message, level = 'info') {
    const logsContent = document.getElementById('logs-content');
    if (!logsContent) return;
    
    const entry = document.createElement('div');
    entry.className = `log-entry log-${level}`;
    
    const now = new Date();
    const timeStr = now.toLocaleTimeString();
    
    entry.innerHTML = `<span class="log-timestamp">[${timeStr}]</span>${message}`;
    
    logsContent.insertBefore(entry, logsContent.firstChild);
    
    while (logsContent.children.length > 50) {
        logsContent.removeChild(logsContent.lastChild);
    }
    
    logsContent.scrollTop = 0;
    
    if (level === 'error') {
        state.logs.hasError = true;
    }
    
    updateLogsLED();
}

function updateLogsLED() {
    const led = document.getElementById('logs-led');
    if (led) {
        if (state.logs.hasError) {
            led.className = 'status-dot red';
        } else {
            led.className = 'status-dot green';
        }
    }
}

// History records functionality
function initializeHistory() {
    updateHistory();
}

function addHistory(category, action, timestamp) {
    state.history.records.unshift({
        category,
        action,
        timestamp: timestamp || new Date()
    });
    
    // Keep only the latest 20 records
    if (state.history.records.length > 20) {
        state.history.records = state.history.records.slice(0, 20);
    }
    
    updateHistory();
}

function updateHistory() {
    const historyContent = document.getElementById('history-content');
    if (!historyContent) return;
    
    if (state.history.records.length === 0) {
        historyContent.innerHTML = '<div class="history-placeholder">No history records</div>';
        return;
    }
    
    historyContent.innerHTML = '';
    state.history.records.forEach(record => {
        const item = document.createElement('div');
        item.className = 'history-item';
        const timeStr = record.timestamp.toLocaleString();
        item.innerHTML = `<strong>${record.category}:</strong> ${record.action}<br><small>${timeStr}</small>`;
        historyContent.appendChild(item);
    });
}

// Update UI
function updateUI() {
    updateStatusBar();
    updateLogsLED();
    
    const historyLed = document.getElementById('history-led');
    if (historyLed) {
        historyLed.className = state.history.records.length > 0 ? 'status-dot green' : 'status-dot gray';
    }
}

