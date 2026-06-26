from flask import Flask, jsonify
from flask_cors import CORS
from waitress import serve
import time
import socket

from plc_connection import read_coils, write_coil

app = Flask(__name__)
CORS(app)

OUTPUTS = {
    "pump": 1280,
    "fans": 1281,
    "drainHydro": 1282,
    "pumpAqua": 1283,
    "drainAqua": 1284,
    "pumpIronHydro": 1287,
    "pumpNpkHydro": 1288,
    "valveAqua1": 1289,
    "pumpAcideAqua": 1290,
    "pumpNpkAqua": 1291,
    "valveAqua2": 1292,
    "AcideHydro1": 1293,
    "AcideHydro2": 1294,
}

LIVE_DATA = {
    "success": False,
    "system_status": "STARTING",
    "internet_status": "CHECKING",
    "plc_status": "CHECKING",
    "devices": {}
}

def check_internet():
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=1)
        return True
    except Exception:
        return False

def offline_devices(status_text="PLC_OFFLINE"):
    return {
        device: {
            "address": address,
            "state": -1,
            "status": status_text
        }
        for device, address in OUTPUTS.items()
    }

def read_all_outputs():

    internet_ok = check_internet()

    try:

        start_addr = min(OUTPUTS.values())
        end_addr = max(OUTPUTS.values())
        count = end_addr - start_addr + 1

        bits = read_coils(start_addr, count)

        data = {}

        for device, address in OUTPUTS.items():

            state = bool(bits[address - start_addr])

            data[device] = {
                "address": address,
                "state": int(state),
                "status": "ON" if state else "OFF"
            }

        return {
            "success": True,
            "system_status": "OK",
            "internet_status": "ONLINE" if internet_ok else "NO_INTERNET",
            "plc_status": "PLC_ONLINE",
            "devices": data
        }

    except Exception as e:

        return {
            "success": False,
            "system_status": "ERROR",
            "internet_status": "ONLINE" if internet_ok else "NO_INTERNET",
            "plc_status": "PLC_ERROR",
            "error": str(e),
            "devices": offline_devices("PLC_ERROR")
        }

def plc_background_reader():

    global LIVE_DATA

    while True:

        LIVE_DATA = read_all_outputs()

        time.sleep(2)

@app.route("/")
def home():

    return jsonify({
        "message": "PLC API Running",
        "status_all": "/status/all",
        "devices": list(OUTPUTS.keys())
    })

@app.route("/status/all")
def status_all():

    return jsonify(LIVE_DATA)

@app.route("/<device>/status")
def status(device):

    if device not in OUTPUTS:
        return jsonify({
            "success": False,
            "error": "Unknown device"
        })

    device_data = LIVE_DATA.get("devices", {}).get(device)

    if not device_data:
        return jsonify({
            "success": False,
            "status": "NO_DATA"
        })

    return jsonify({
        "success": LIVE_DATA.get("success", False),
        "internet_status": LIVE_DATA.get("internet_status"),
        "plc_status": LIVE_DATA.get("plc_status"),
        **device_data
    })

@app.route("/<device>/<action>")
def control(device, action):

    if device not in OUTPUTS:

        return jsonify({
            "success": False,
            "error": "Unknown device"
        })

    if action == "on":
        state = True

    elif action == "off":
        state = False

    else:
        return jsonify({
            "success": False,
            "error": "Use on/off"
        })

    try:

        address = OUTPUTS[device]

        write_coil(address, state)

        LIVE_DATA.setdefault("devices", {})

        LIVE_DATA["devices"][device] = {
            "address": address,
            "state": int(state),
            "status": "ON" if state else "OFF"
        }

        return jsonify({
            "success": True,
            "device": device,
            "state": int(state),
            "status": "ON" if state else "OFF",
            "address": address
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        })

def start_output_reader():
    plc_background_reader()

def start_flask_api():
    serve(app, host="0.0.0.0", port=5000, threads=8)