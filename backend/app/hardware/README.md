# Hardware Control Module - Manual Operation Only

## Overview

This module provides **MANUAL-ONLY** hardware control for:
- **Servo**: Grinder angle positioning (0-180°)
- **LED**: Camera illumination (on/off)
- **Camera**: Image capture with automatic LED control

## CRITICAL: Not Automated

### What This Module IS:
✅ Manual control via dashboard API calls  
✅ Explicit user-triggered actions  
✅ Independent of QC pipeline  
✅ Safe mock fallback when hardware unavailable  

### What This Module IS NOT:
❌ NOT part of automated QC loop  
❌ NOT triggered by PM2.5 thresholds  
❌ NOT part of scheduler sampling  
❌ NOT a feedback control system  
❌ NOT part of ACCEPT/REJECT logic  

## Architecture

```
Dashboard UI (Frontend)
         ↓ [Manual Button Click]
    API Endpoint (/api/hardware/*)
         ↓
  Hardware Controller (servo/led/camera)
         ↓
  GPIO/PWM/Camera Hardware
    (with mock fallback)
```

## API Endpoints

All endpoints under `/api/hardware/`:

### Servo Control
- `POST /servo/set` - Set angle (0-180°)
  - Body: `{"angle": 90.0}`
  - Response: `{"success": true, "angle": 90.0, "mode": "hardware"}`
- `GET /servo/angle` - Get current angle
  - Response: `{"angle": 90.0, "unit": "degrees", "range": [0, 180]}`

### LED Control
- `POST /led/on` - Turn LED on
  - Response: `{"success": true, "state": "on", "mode": "hardware"}`
- `POST /led/off` - Turn LED off
  - Response: `{"success": true, "state": "off", "mode": "hardware"}`
- `GET /led/state` - Get LED state
  - Response: `{"state": "off", "is_on": false}`

### Camera Capture
- `POST /camera/capture` - Capture image with LED
  - Automatically turns LED on → capture → LED off
  - Response: `{"success": true, "filepath": "/path/to/image.jpg", "filename": "capture_20260120_153045.jpg"}`

### Status
- `GET /status` - Get all hardware status
  - Response: `{"servo_angle": 90.0, "led_state": "off", "timestamp": 1234567890.0}`

## Hardware Configuration

### GPIO Pin Assignments (BCM numbering)
- **Servo**: GPIO 17 (PWM)
- **LED**: GPIO 18 (Digital out)
- **Camera**: Raspberry Pi Camera Module (CSI interface)

### Servo Specifications
- Type: Standard hobby servo (180° rotation)
- PWM Frequency: 50 Hz
- Pulse Width: 0.5ms (0°) to 2.5ms (180°)
- Default Position: 90° (neutral)

### LED Specifications
- Type: GPIO-controlled LED
- Current: Managed via appropriate resistor
- State: Binary (on/off)

### Camera Specifications
- Type: Raspberry Pi Camera Module v2/v3
- Interface: CSI (Camera Serial Interface)
- Library: picamera2
- Format: JPEG (quality 95)
- Storage: `app/storage/captures/`

## Dependencies

### Required Python Packages
```bash
# Hardware control (Raspberry Pi only)
gpiozero>=2.0.1      # High-level GPIO interface
pigpio>=1.78         # Precise PWM for servo
picamera2>=0.3.0     # Camera interface

# Image processing (for mock images)
Pillow>=10.0.0       # Optional, for mock mode
```

### Installation
```bash
# On Raspberry Pi
pip install gpiozero pigpio picamera2 Pillow

# Start pigpio daemon (required for servo)
sudo pigpiod

# Enable camera interface
sudo raspi-config  # → Interface Options → Camera → Enable
```

## Mock Mode

When hardware is unavailable (non-Raspberry Pi or hardware failure), the system automatically falls back to **mock mode**:

- **Servo**: State stored in memory, no physical movement
- **LED**: State stored in memory, no GPIO output
- **Camera**: Generates placeholder images with PIL

Mock mode is detected automatically via:
```python
from app.settings import is_raspberry_pi
use_mock = not is_raspberry_pi()
```

## Safety Features

### Angle Limits
- Servo angle constrained to 0-180°
- API validation rejects out-of-range values
- Prevents hardware damage from invalid positions

### Concurrency Protection
- Each controller uses `asyncio.Lock`
- Prevents simultaneous operations
- Ensures sequential execution

### Automatic Cleanup
- Servo returns to neutral position (90°) on shutdown
- LED turned off on shutdown
- Camera resources released properly

### LED Auto-Off
- Camera capture automatically turns LED off after capture
- Even if capture fails, LED is turned off in `finally` block
- Prevents LED staying on indefinitely

## Usage Example

### Python (Direct)
```python
from app.hardware import get_servo_controller, get_led_controller, get_camera_controller

# Servo control
servo = get_servo_controller()
await servo.set_angle(45.0)  # Set to 45°
current = servo.get_angle()   # Read current angle

# LED control
led = get_led_controller()
await led.led_on()   # Turn on
await led.led_off()  # Turn off

# Camera capture (with automatic LED)
camera = get_camera_controller()
result = await camera.capture_image()
print(result['filepath'])  # Path to captured image
```

### HTTP API (Dashboard)
```bash
# Set servo angle
curl -X POST http://localhost:8000/api/hardware/servo/set \
  -H "Content-Type: application/json" \
  -d '{"angle": 45.0}'

# Turn LED on
curl -X POST http://localhost:8000/api/hardware/led/on

# Capture image
curl -X POST http://localhost:8000/api/hardware/camera/capture

# Get status
curl http://localhost:8000/api/hardware/status
```

## Integration Notes

### NO Integration With:
- ❌ `app/core/scheduler.py` - Background sampling scheduler
- ❌ `app/services/analysis/` - QC analysis pipeline
- ❌ `app/services/sensor_manager.py` - Sensor sampling
- ❌ `app/services/experiments/` - Experiment lifecycle

### Integration Points:
- ✅ `app/main.py` - Router registration and cleanup
- ✅ Dashboard UI - Manual control buttons
- ✅ Optional: Experiment metadata logging (future)

## Metadata Logging (Optional Future Enhancement)

To log hardware state to experiment metadata:

1. Add fields to `meta.json`:
```json
{
  "hardware_state": {
    "servo_angle": 45.0,
    "led_state": "off",
    "captures": ["capture_20260120_153045.jpg"]
  }
}
```

2. Call hardware getters before/after experiment:
```python
# In experiment logger
servo = get_servo_controller()
led = get_led_controller()

metadata["hardware_state"] = {
    "servo_angle": servo.get_angle(),
    "led_state": "on" if led.get_state() else "off",
}
```

**Note**: This is OPTIONAL and does NOT affect QC logic.

## Troubleshooting

### Servo Not Moving
1. Check pigpio daemon: `sudo pigpiod`
2. Verify GPIO pin connection (BCM 17)
3. Check power supply (servos need external power for high torque)
4. Look for errors in logs: `tail -f logs/app.log`

### Camera Not Working
1. Enable camera interface: `sudo raspi-config`
2. Reboot after enabling
3. Test with: `rpicam-hello` (command-line tool)
4. Check ribbon cable connection

### LED Not Illuminating
1. Check GPIO pin connection (BCM 18)
2. Verify resistor value (220Ω - 1kΩ typical)
3. Test with: `pinout` command
4. Check LED polarity (anode to GPIO, cathode to ground via resistor)

### Mock Mode Forced
- System automatically uses mock mode on non-Raspberry Pi
- Check logs for: "Falling back to MOCK"
- This is normal for development on PC/Mac

## Testing

### Unit Tests (with Mock)
```bash
cd operation\ screen/backend
pytest tests/test_hardware.py
```

### Manual Testing (on Raspberry Pi)
```bash
# Start backend
python -m uvicorn app.main:app --reload

# In another terminal, test endpoints
curl -X POST http://localhost:8000/api/hardware/servo/set -d '{"angle": 90}' -H "Content-Type: application/json"
curl -X POST http://localhost:8000/api/hardware/led/on
curl -X POST http://localhost:8000/api/hardware/camera/capture
curl http://localhost:8000/api/hardware/status
```

## Code Structure

```
app/hardware/
├── __init__.py           # Module exports
├── README.md            # This file
├── servo.py             # Servo controller (0-180° angle)
├── led.py               # LED controller (on/off)
└── camera.py            # Camera controller (capture with LED)

app/api/routers/
└── hardware.py          # FastAPI endpoints

app/main.py              # Router registration + cleanup
```

## License

Part of IntelliRock system. Internal use only.
