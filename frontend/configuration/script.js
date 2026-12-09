// Configuration Page JavaScript
// State management
const state = {
    parameters: {
        grindingDuration: 60,
        servoSpeed: 750,
        cameraDelay: 800,
        updateInterval: 1000
    },
    systemInfo: {
        version: 'v1.0.0',
        hardwareModel: 'Raspberry Pi 4',
        osVersion: 'Raspberry Pi OS',
        uptime: 0,
        lastUpdate: null,
        storage: { used: 0, total: 0 }
    },
    system: {
        connected: true,
        mode: 'Idle',
        pmValue: null
    }
};

// Default parameters
const defaultParameters = {
    grindingDuration: 60,
    servoSpeed: 750,
    cameraDelay: 800,
    updateInterval: 1000
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeStatusBar();
    initializeParameters();
    initializeSystemInfo();
    updateUI();
    
    // Periodically update system information
    setInterval(updateSystemInfo, 5000);
    updateUptime();
    setInterval(updateUptime, 1000);
});

// Update status bar
function initializeStatusBar() {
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

// Parameter configuration
function initializeParameters() {
    // Load saved parameters from localStorage
    const savedParams = localStorage.getItem('intellirock-parameters');
    if (savedParams) {
        try {
            state.parameters = { ...defaultParameters, ...JSON.parse(savedParams) };
        } catch (e) {
            console.error('Failed to load parameters:', e);
        }
    }
    
    // Set input field values
    document.getElementById('grinding-duration').value = state.parameters.grindingDuration;
    document.getElementById('servo-duration').value = state.parameters.servoSpeed;
    document.getElementById('camera-delay').value = state.parameters.cameraDelay;
    document.getElementById('update-interval').value = state.parameters.updateInterval;
    
    // Save button
    const saveBtn = document.getElementById('save-parameters');
    if (saveBtn) {
        saveBtn.addEventListener('click', () => {
            saveParameters();
        });
    }
    
    // Reset button
    const resetBtn = document.getElementById('reset-parameters');
    if (resetBtn) {
        resetBtn.addEventListener('click', () => {
            resetParameters();
        });
    }
}

function saveParameters() {
    const grindingDuration = parseInt(document.getElementById('grinding-duration').value) || 60;
    const servoSpeed = parseInt(document.getElementById('servo-duration').value) || 750;
    const cameraDelay = parseInt(document.getElementById('camera-delay').value) || 800;
    const updateInterval = parseInt(document.getElementById('update-interval').value) || 1000;
    
    state.parameters = {
        grindingDuration: Math.max(1, Math.min(600, grindingDuration)),
        servoSpeed: Math.max(100, Math.min(5000, servoSpeed)),
        cameraDelay: Math.max(100, Math.min(5000, cameraDelay)),
        updateInterval: Math.max(100, Math.min(10000, updateInterval))
    };
    
    // Save to localStorage
    localStorage.setItem('intellirock-parameters', JSON.stringify(state.parameters));
    
    // Visual feedback
    const saveBtn = document.getElementById('save-parameters');
    if (saveBtn) {
        const originalText = saveBtn.textContent;
        saveBtn.textContent = 'SAVED!';
        saveBtn.style.backgroundColor = '#10b981';
        setTimeout(() => {
            saveBtn.textContent = originalText;
            saveBtn.style.backgroundColor = '';
        }, 2000);
    }
}

function resetParameters() {
    state.parameters = { ...defaultParameters };
    
    document.getElementById('grinding-duration').value = state.parameters.grindingDuration;
    document.getElementById('servo-duration').value = state.parameters.servoSpeed;
    document.getElementById('camera-delay').value = state.parameters.cameraDelay;
    document.getElementById('update-interval').value = state.parameters.updateInterval;
    
    localStorage.removeItem('intellirock-parameters');
}

// System information
function initializeSystemInfo() {
    updateSystemInfoDisplay();
    
    const refreshBtn = document.getElementById('refresh-system-info');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            updateSystemInfo();
            updateSystemInfoDisplay();
        });
    }
    
    const checkUpdatesBtn = document.getElementById('check-updates');
    if (checkUpdatesBtn) {
        checkUpdatesBtn.addEventListener('click', () => {
            checkUpdates();
        });
    }
}

function updateSystemInfo() {
    // Simulate system information update
    state.systemInfo.storage = {
        used: Math.floor(Math.random() * 50) + 20,
        total: 100
    };
}

function updateSystemInfoDisplay() {
    document.getElementById('system-version').textContent = state.systemInfo.version;
    document.getElementById('hardware-model').textContent = state.systemInfo.hardwareModel;
    document.getElementById('os-version').textContent = state.systemInfo.osVersion;
    
    const storageEl = document.getElementById('storage');
    if (storageEl) {
        storageEl.textContent = `${state.systemInfo.storage.used}GB / ${state.systemInfo.storage.total}GB`;
    }
    
    const lastUpdateEl = document.getElementById('last-update');
    if (lastUpdateEl) {
        if (state.systemInfo.lastUpdate) {
            lastUpdateEl.textContent = state.systemInfo.lastUpdate.toLocaleString();
        } else {
            lastUpdateEl.textContent = 'Never';
        }
    }
}

function updateUptime() {
    state.systemInfo.uptime += 1;
    const hours = Math.floor(state.systemInfo.uptime / 3600);
    const minutes = Math.floor((state.systemInfo.uptime % 3600) / 60);
    const seconds = state.systemInfo.uptime % 60;
    
    const uptimeEl = document.getElementById('uptime');
    if (uptimeEl) {
        uptimeEl.textContent = `${hours}h ${minutes}m ${seconds}s`;
    }
}

function checkUpdates() {
    const checkUpdatesBtn = document.getElementById('check-updates');
    if (checkUpdatesBtn) {
        checkUpdatesBtn.disabled = true;
        checkUpdatesBtn.textContent = 'CHECKING...';
        
        setTimeout(() => {
            checkUpdatesBtn.disabled = false;
            checkUpdatesBtn.textContent = 'CHECK UPDATES';
            
            // Simulate check result
            const hasUpdate = Math.random() > 0.7;
            if (hasUpdate) {
                checkUpdatesBtn.textContent = 'UPDATE AVAILABLE';
                checkUpdatesBtn.style.backgroundColor = '#10b981';
                setTimeout(() => {
                    checkUpdatesBtn.textContent = 'CHECK UPDATES';
                    checkUpdatesBtn.style.backgroundColor = '';
                }, 3000);
            } else {
                checkUpdatesBtn.textContent = 'UP TO DATE';
                checkUpdatesBtn.style.backgroundColor = '#60a5fa';
                setTimeout(() => {
                    checkUpdatesBtn.textContent = 'CHECK UPDATES';
                    checkUpdatesBtn.style.backgroundColor = '';
                }, 2000);
            }
        }, 1500);
    }
}

// Update UI
function updateUI() {
    updateStatusBar();
    updateSystemInfoDisplay();
}

