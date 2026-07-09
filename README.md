# Low-Cost IoT Smart Street Lighting and Vehicle Counting System

An IoT system that uses an ESP32 with ultrasonic and LDR sensors to monitor traffic, control street lights, and predict vehicle counts using linear regression.

## Architecture

```
ESP32 (Arduino) ──Serial──► Flask Server ──► SQLite DB
                    │                         │
                    │                   ┌─────┘
                    ▼                   ▼
              Real-Time Data      ML Predictions
                    │                   │
                    └───────► Dashboard ◄┘
```

## Hardware Setup

| Component | Pin |
|-----------|-----|
| LDR Sensor | GPIO 34 |
| Ultrasonic A (TRIG/ECHO) | GPIO 12 / 13 |
| Ultrasonic B (TRIG/ECHO) | GPIO 14 / 27 |
| LED A | GPIO 25 |
| LED B | GPIO 26 |

### Features
- **Vehicle Counting** – Ultrasonic sensors detect vehicles passing through two lanes (A & B)
- **Adaptive Street Lighting** – LEDs turn on automatically at night only when a vehicle is detected
- **LDR-Based Day/Night Detection** – Threshold at LDR value < 2000
- **Time Sync** – Server syncs epoch time to ESP32 on connection
- **ML Predictions** – Linear regression model predicts future vehicle counts with confidence scoring
- **Real-Time Dashboard** – Web UI with live sensor values, history chart, and raw data logs
- **Light/Dark Theme** – Toggleable UI theme persisted in localStorage

## Setup

### 1. Upload firmware to ESP32

Flash `sketch_jul8a/sketch_jul8a.ino` via Arduino IDE.

### 2. Install Python dependencies

```bash
pip install flask flask-cors pyserial numpy scikit-learn
```

### 3. Run the server

```bash
python server.py
```

The dashboard is available at `http://localhost:5000`.

## API Endpoints

| Route | Description |
|-------|-------------|
| `GET /` | Serves the dashboard |
| `GET /api/data` | All current sensor readings + prediction |
| `GET /api/data/<sensor>` | Single sensor value |
| `GET /api/predict` | ML prediction only |
| `GET /api/history` | Last 100 log entries |

## Data Format

ESP32 transmits CSV over serial:

```
Timestamp, LaneA_Distance, LaneB_Distance, LDR, LaneA_Count, LaneB_Count
```

## Database

Data is logged to `traffic.db` every 10 seconds. The ML model retrains every 30 seconds using the last 100 rows.

