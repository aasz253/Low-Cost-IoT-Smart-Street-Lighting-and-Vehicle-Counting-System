import os
import sqlite3
import threading
import serial
import time
import numpy as np
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from sklearn.linear_model import LinearRegression

app = Flask(__name__, static_folder=".")
CORS(app)

BAUD_RATE = 115200
DB_PATH = "traffic.db"

data = {
    "carCountA": 0,
    "carCountB": 0,
    "distA": -1,
    "distB": -1,
    "lightA": False,
    "lightB": False,
    "ldrValue": 0,
    "isNight": False,
    "timestamp": "",
    "connected": False,
    "raw": [],
}

prediction = {"carCountA_next": None, "carCountB_next": None, "confidence": None}

# ---- Database ----

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT,
            car_a INTEGER,
            car_b INTEGER,
            dist_a REAL,
            dist_b REAL,
            ldr INTEGER,
            night INTEGER
        )
    """)
    conn.commit()
    conn.close()

def log_to_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO logs (ts, car_a, car_b, dist_a, dist_b, ldr, night) VALUES (?,?,?,?,?,?,?)",
        (data["timestamp"], data["carCountA"], data["carCountB"],
         data["distA"], data["distB"], data["ldrValue"], int(data["isNight"]))
    )
    conn.commit()
    conn.close()

# ---- AI Training ----

def train_model(sensor_col):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(f"SELECT id, {sensor_col} FROM logs ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    if len(rows) < 10:
        return None, None
    X = np.array([r[0] for r in rows], dtype=float).reshape(-1, 1)
    y = np.array([r[1] for r in rows], dtype=float)
    model = LinearRegression()
    model.fit(X, y)
    next_id = rows[0][0] + 1
    pred = model.predict(np.array([[next_id]]))[0]
    score = model.score(X, y)
    return pred, score

def retrain():
    global prediction
    while True:
        time.sleep(30)
        try:
            pred_a, score_a = train_model("car_a")
            pred_b, score_b = train_model("car_b")
            if pred_a is not None or pred_b is not None:
                prediction = {
                    "carCountA_next": round(pred_a) if pred_a is not None else None,
                    "carCountB_next": round(pred_b) if pred_b is not None else None,
                    "confidence": round((score_a + score_b) / 2, 3) if score_a is not None and score_b is not None else None,
                }
        except Exception as e:
            print(f"Train error: {e}")

# ---- Serial ----

def find_port():
    for p in ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyACM0", "/dev/ttyACM1"]:
        if os.path.exists(p):
            return p
    return None

def serial_reader():
    global data
    ser = None
    last_log = 0

    while True:
        if ser is None or not ser.is_open:
            port = find_port()
            if port:
                try:
                    ser = serial.Serial(port, BAUD_RATE, timeout=1)
                    data["connected"] = True
                    print(f"Connected to ESP32 on {port}")
                    ser.write(f"TIME:{int(time.time())}\n".encode())
                    time.sleep(2)
                except Exception as e:
                    print(f"Failed to open {port}: {e}")
                    ser = None
                    data["connected"] = False
                    time.sleep(3)
                    continue
            else:
                data["connected"] = False
                time.sleep(3)
                continue

        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            data["raw"].append(line)
            if len(data["raw"]) > 100:
                data["raw"].pop(0)

            if line.startswith("Timestamp"):
                continue

            parts = line.split(",")
            if len(parts) == 6:
                try:
                    ts, da, db, ldr, ca, cb = parts
                    data["timestamp"] = ts.strip()
                    data["distA"] = round(float(da), 1)
                    data["distB"] = round(float(db), 1)
                    data["ldrValue"] = int(ldr)
                    data["carCountA"] = int(ca)
                    data["carCountB"] = int(cb)
                    data["isNight"] = data["ldrValue"] < 2000
                    data["lightA"] = 0 < data["distA"] < 20
                    data["lightB"] = 0 < data["distB"] < 20
                except ValueError:
                    pass

            now = time.time()
            if now - last_log >= 10:
                log_to_db()
                last_log = now

        except serial.SerialException:
            print("Disconnected, retrying...")
            data["connected"] = False
            ser = None
            time.sleep(3)
        except Exception as e:
            print(f"Read error: {e}")
            time.sleep(1)

# ---- Routes ----

@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/api/data")
def get_data():
    return jsonify({**data, "prediction": prediction})

@app.route("/api/data/<sensor>")
def get_sensor(sensor):
    if sensor in data:
        return jsonify({sensor: data[sensor]})
    return jsonify({"error": "unknown sensor"}), 404

@app.route("/api/predict")
def get_prediction():
    return jsonify(prediction)

@app.route("/api/history")
def get_history():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT ts, car_a, car_b, dist_a, dist_b, ldr, night FROM logs ORDER BY id DESC LIMIT 100"
    ).fetchall()
    conn.close()
    return jsonify([
        {"ts": r[0], "carA": r[1], "carB": r[2], "distA": r[3], "distB": r[4], "ldr": r[5], "night": bool(r[6])}
        for r in rows
    ])

if __name__ == "__main__":
    init_db()
    threading.Thread(target=serial_reader, daemon=True).start()
    threading.Thread(target=retrain, daemon=True).start()
    app.run(host="0.0.0.0", port=5000, debug=False)
