"""
DHT22 Dashboard — Flask + Background Thread + MariaDB (SSH Tunnel)

ระบบอ่านค่าเซ็นเซอร์ DHT22 จาก Arduino ผ่าน Serial Port
แล้วบันทึกลง MariaDB บน CED NRRU Server ผ่าน SSH Tunnel

API Endpoints:
  GET /              — Dashboard หน้าเว็บแสดงค่า Real-time
  GET /api/sensor    — ค่าล่าสุดจาก memory (เร็วมาก)
  GET /api/history/db — 100 รายการล่าสุดจาก MariaDB
  GET /api/stats     — สถิติวันนี้ (AVG, MIN, MAX)
"""
import argparse
import json
import logging
import threading
import time
from datetime import datetime

import serial
import serial.tools.list_ports
import pymysql
from flask import Flask, jsonify, render_template_string

from config import DB_CONFIG, SERIAL_BAUD

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

# ── Shared State ──
sensor_state = {
    "temp": None,
    "hum": None,
    "heat_index": None,
    "updated_at": None,
    "error": None,
    "port": None,
    "connected": False,
    "read_count": 0,
}
state_lock = threading.Lock()


# ── DB Helper ──
def get_db():
    return pymysql.connect(**DB_CONFIG)


def save_to_db(temp, hum, hi):
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sensor_readings (temperature, humidity, heat_index)"
                " VALUES (%s, %s, %s)",
                (temp, hum, hi),
            )
        conn.commit()
        conn.close()
        log.debug(f"DB saved: temp={temp} hum={hum} hi={hi}")
    except Exception as e:
        log.error(f"DB save error: {e}")


# ── Heat Index (Rothfusz / NOAA) ──
def calc_heat_index(t, h):
    if t is None or h is None:
        return None
    tf = t * 9 / 5 + 32
    if tf < 80:
        hi_f = 0.5 * (tf + 61 + ((tf - 68) * 1.2) + (h * 0.094))
    else:
        hi_f = (
            -42.379
            + 2.04901523 * tf
            + 10.14333127 * h
            - 0.22475541 * tf * h
            - 0.00683783 * tf * tf
            - 0.05481717 * h * h
            + 0.00122874 * tf * tf * h
            + 0.00085282 * tf * h * h
            - 0.00000199 * tf * tf * h * h
        )
    return round((hi_f - 32) * 5 / 9, 1)


# ── Auto-detect Arduino ──
def find_arduino_port():
    for p in serial.tools.list_ports.comports():
        desc = (p.description or "") + " " + (p.manufacturer or "")
        for kw in ["CH340", "CH341", "CP210", "FTDI", "Arduino"]:
            if kw.upper() in desc.upper():
                return p.device
    return None


# ── Background Serial Reader + DB Writer ──
def serial_reader(port_name, baud_rate):
    while True:
        ser = None
        try:
            ser = serial.Serial(port_name, baud_rate, timeout=5)
            log.info(f"Serial opened: {port_name}")
            with state_lock:
                sensor_state["port"] = port_name
                sensor_state["connected"] = True
                sensor_state["error"] = None
            while True:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" in data:
                    with state_lock:
                        sensor_state["error"] = data["error"]
                    continue
                temp = data.get("temp")
                hum = data.get("hum") or data.get("humidity")
                hi = calc_heat_index(temp, hum)
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with state_lock:
                    sensor_state.update(
                        {
                            "temp": temp,
                            "hum": hum,
                            "heat_index": hi,
                            "updated_at": now,
                            "error": None,
                            "read_count": sensor_state["read_count"] + 1,
                        }
                    )
                save_to_db(temp, hum, hi)
                log.info(f"OK temp={temp} hum={hum} hi={hi}")
        except serial.SerialException as e:
            log.error(f"Serial error: {e}")
            with state_lock:
                sensor_state["connected"] = False
                sensor_state["error"] = str(e)
        finally:
            if ser and ser.is_open:
                try:
                    ser.close()
                except Exception:
                    pass
        time.sleep(3)


# ── Dashboard HTML ──
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DHT22 Dashboard — IoT Chicken</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: 'Segoe UI', Tahoma, sans-serif;
    background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    color: #fff; min-height: 100vh; padding: 20px;
  }
  h1 { text-align: center; margin-bottom: 20px; font-size: 1.8em; }
  .status { text-align: center; margin-bottom: 20px; }
  .status .dot {
    display: inline-block; width: 12px; height: 12px;
    border-radius: 50%; margin-right: 8px;
  }
  .dot.on { background: #00e676; box-shadow: 0 0 8px #00e676; }
  .dot.off { background: #ff1744; box-shadow: 0 0 8px #ff1744; }
  .cards {
    display: flex; flex-wrap: wrap; justify-content: center; gap: 20px;
    margin-bottom: 30px;
  }
  .card {
    background: rgba(255,255,255,0.08); border-radius: 16px;
    padding: 24px 32px; min-width: 200px; text-align: center;
    backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.15);
  }
  .card .label { font-size: 0.9em; opacity: 0.7; margin-bottom: 8px; }
  .card .value { font-size: 2.4em; font-weight: bold; }
  .card .unit { font-size: 0.6em; opacity: 0.6; }
  .temp .value { color: #ff7043; }
  .hum .value { color: #42a5f5; }
  .hi .value { color: #ffd54f; }
  table {
    width: 100%; max-width: 900px; margin: 0 auto;
    border-collapse: collapse; background: rgba(255,255,255,0.05);
    border-radius: 12px; overflow: hidden;
  }
  th, td { padding: 10px 16px; text-align: center; }
  th { background: rgba(255,255,255,0.1); font-size: 0.85em; opacity: 0.8; }
  td { border-top: 1px solid rgba(255,255,255,0.06); font-size: 0.9em; }
  .error { color: #ff5252; text-align: center; margin: 10px; }
  .stats { text-align: center; margin: 20px 0; opacity: 0.7; font-size: 0.85em; }
</style>
</head>
<body>
<h1>DHT22 Dashboard</h1>
<div class="status">
  <span class="dot" id="dot"></span>
  <span id="statusText">Connecting...</span>
</div>
<div class="cards">
  <div class="card temp">
    <div class="label">Temperature</div>
    <div class="value" id="temp">--</div>
    <div class="unit">&deg;C</div>
  </div>
  <div class="card hum">
    <div class="label">Humidity</div>
    <div class="value" id="hum">--</div>
    <div class="unit">%RH</div>
  </div>
  <div class="card hi">
    <div class="label">Heat Index</div>
    <div class="value" id="hi">--</div>
    <div class="unit">&deg;C</div>
  </div>
</div>
<div class="stats" id="stats"></div>
<h2 style="text-align:center;margin-bottom:12px;font-size:1.1em;opacity:0.8;">
  Recent Readings (MariaDB)
</h2>
<table>
  <thead><tr>
    <th>#</th><th>Temp (&deg;C)</th><th>Humidity (%)</th>
    <th>Heat Index (&deg;C)</th><th>Recorded At</th>
  </tr></thead>
  <tbody id="histBody"><tr><td colspan="5">Loading...</td></tr></tbody>
</table>
<div class="error" id="error"></div>

<script>
async function fetchSensor() {
  try {
    const r = await fetch('/api/sensor');
    const d = await r.json();
    document.getElementById('temp').textContent = d.temp !== null ? d.temp : '--';
    document.getElementById('hum').textContent = d.hum !== null ? d.hum : '--';
    document.getElementById('hi').textContent = d.heat_index !== null ? d.heat_index : '--';
    const dot = document.getElementById('dot');
    const st = document.getElementById('statusText');
    if (d.connected) {
      dot.className = 'dot on';
      st.textContent = 'Connected: ' + d.port + ' | Readings: ' + d.read_count;
    } else {
      dot.className = 'dot off';
      st.textContent = d.error || 'Disconnected';
    }
    document.getElementById('error').textContent = d.error || '';
  } catch(e) {
    document.getElementById('error').textContent = 'Fetch error: ' + e;
  }
}

async function fetchHistory() {
  try {
    const r = await fetch('/api/history/db');
    const rows = await r.json();
    if (rows.error) {
      document.getElementById('histBody').innerHTML =
        '<tr><td colspan="5" class="error">' + rows.error + '</td></tr>';
      return;
    }
    const html = rows.slice(0, 20).map(r =>
      '<tr><td>' + r.id + '</td><td>' + r.temp + '</td><td>' + r.hum +
      '</td><td>' + (r.hi !== null ? r.hi : '-') + '</td><td>' +
      r.recorded_at + '</td></tr>'
    ).join('');
    document.getElementById('histBody').innerHTML = html || '<tr><td colspan="5">No data</td></tr>';
  } catch(e) {
    document.getElementById('histBody').innerHTML =
      '<tr><td colspan="5" class="error">' + e + '</td></tr>';
  }
}

async function fetchStats() {
  try {
    const r = await fetch('/api/stats');
    const d = await r.json();
    if (d.total > 0) {
      document.getElementById('stats').textContent =
        'Today: ' + d.total + ' readings | Avg: ' + d.avg_temp + ' C, ' +
        d.avg_hum + ' % | Range: ' + d.min_temp + '-' + d.max_temp + ' C';
    }
  } catch(e) {}
}

setInterval(fetchSensor, 2000);
setInterval(fetchHistory, 10000);
setInterval(fetchStats, 15000);
fetchSensor();
fetchHistory();
fetchStats();
</script>
</body>
</html>
"""

# ── Flask App ──
app = Flask(__name__)


@app.route("/api/sensor")
def api_sensor():
    """ค่าล่าสุดจาก memory (เร็วมาก)"""
    with state_lock:
        return jsonify(sensor_state)


@app.route("/api/history/db")
def api_history_db():
    """100 รายการล่าสุดจาก MariaDB บน CED Server"""
    try:
        conn = get_db()
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                "SELECT id, temperature AS temp, humidity AS hum,"
                " heat_index AS hi, recorded_at"
                " FROM sensor_readings ORDER BY id DESC LIMIT 100"
            )
            rows = cur.fetchall()
        conn.close()
        for r in rows:
            r["recorded_at"] = str(r["recorded_at"])
        return jsonify(rows)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/stats")
def api_stats():
    """สถิติวันนี้ — ค่าเฉลี่ย, สูงสุด, ต่ำสุด"""
    try:
        conn = get_db()
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                "SELECT COUNT(*) AS total,"
                " ROUND(AVG(temperature),1) AS avg_temp,"
                " ROUND(MIN(temperature),1) AS min_temp,"
                " ROUND(MAX(temperature),1) AS max_temp,"
                " ROUND(AVG(humidity),1) AS avg_hum"
                " FROM sensor_readings WHERE DATE(recorded_at)=CURDATE()"
            )
            row = cur.fetchone()
        conn.close()
        return jsonify(row)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DHT22 Dashboard Server")
    parser.add_argument("--port", "-p", help="Serial port (e.g. COM7, /dev/ttyUSB0)")
    parser.add_argument("--baud", "-b", type=int, default=SERIAL_BAUD)
    parser.add_argument("--flask-port", type=int, default=5000)
    args = parser.parse_args()

    serial_port = args.port or find_arduino_port()
    if not serial_port:
        log.error("ไม่พบ Arduino! ใช้ --port COM7 หรือ --port /dev/ttyUSB0")
        exit(1)

    t = threading.Thread(
        target=serial_reader, args=(serial_port, args.baud), daemon=True
    )
    t.start()
    app.run(
        host="0.0.0.0",
        port=args.flask_port,
        debug=False,
        use_reloader=False,
    )
