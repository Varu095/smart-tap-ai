"""
Smart Tap AI — Hardware Bridge (single reader + GPS + demo button)
--------------------------------------------------------------------
Sits between the ESP32 (one RC522 reader + NEO-6M GPS + push button)
and your existing ML pipeline (crowd-level prediction + fare calc +
optimization recommendation).

Tap logic: since there's only ONE reader, the first tap of a card is
treated as "boarding" and the second tap of the SAME card is treated
as "exit" (toggle logic) — this script tracks that state, the board
just reports raw taps.

GPS logic: if both boarding and exit taps have a valid GPS fix AND
the displacement is meaningfully non-zero, the real GPS distance is
used for the fare. Otherwise (very likely indoors, on a stationary
demo rig) it falls back to a fixed demo distance — be upfront about
this in your report; a tabletop rig cannot show genuine displacement.

Button: each press simulates a batch of extra passengers boarding
elsewhere on the route, letting you demonstrate LOW/MEDIUM/HIGH
transitions on demand without needing dozens of real people.

Run:
    pip install pyserial joblib pandas scikit-learn
    python hardware_bridge.py --port COM5          (Windows)
    python hardware_bridge.py --port /dev/ttyUSB0  (Linux/Mac)
"""

import argparse
import csv
import os
import sys
import time
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2

import serial

from crowd_optimization import predict_crowd_level, recommend_action

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

BAUD_RATE = 115200
PASSENGER_PROFILES_CSV = "passenger_profiles.csv"
TRIP_LOG_CSV = "trip_log.csv"
MODEL_PATH = "decision_tree_model.pkl"   # produced by Track A's train_model.py

BASE_FARE = 5.0          # INR
RATE_PER_KM = 1.8        # INR/km
MIN_GPS_DISPLACEMENT_KM = 0.05   # below this, treat as "didn't really move" (stationary rig)
PASSENGERS_PER_BUTTON_PRESS = 5  # how many "extra passengers" one button press simulates


# ---------------------------------------------------------------------
# Passenger profile lookup (maps card UID -> display name, optional)
# ---------------------------------------------------------------------

def load_passenger_profiles(path):
    profiles = {}
    if not os.path.exists(path):
        print(f"[WARN] {path} not found — creating a sample file. Edit it with your real card UIDs.")
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["uid", "passenger_name"])
            writer.writerow(["04A1B2C3", "Passenger 1"])
            writer.writerow(["04D4E5F6", "Passenger 2"])
        return {"04A1B2C3": "Passenger 1", "04D4E5F6": "Passenger 2"}

    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            profiles[row["uid"].upper()] = row["passenger_name"]
    return profiles


# ---------------------------------------------------------------------
# GPS distance (haversine) with fallback for stationary demo rigs
# ---------------------------------------------------------------------

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    return 2 * R * atan2(sqrt(a), sqrt(1 - a))


def compute_distance_km(board_coords, exit_coords, demo_distance_km):
    """
    board_coords / exit_coords: (lat, lon) tuples, or None if no GPS fix.
    Falls back to demo_distance_km if either fix is missing, or if the
    real displacement is too small to be meaningful (stationary rig).
    """
    if board_coords is None or exit_coords is None:
        return demo_distance_km, "fallback (no GPS fix)"

    dist = haversine_km(board_coords[0], board_coords[1], exit_coords[0], exit_coords[1])
    if dist < MIN_GPS_DISPLACEMENT_KM:
        return demo_distance_km, "fallback (no real displacement — stationary rig)"

    return round(dist, 3), "GPS"


# ---------------------------------------------------------------------
# Trip logging
# ---------------------------------------------------------------------

def log_trip(path, row):
    file_exists = os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["uid", "tap_in_time", "tap_out_time", "distance_km",
                              "distance_source", "fare", "crowd_level", "action_code"])
        writer.writerow(row)


# ---------------------------------------------------------------------
# Model loading
# ---------------------------------------------------------------------

def load_model(path):
    if not os.path.exists(path):
        print(f"[INFO] No trained model found at {path} — using rule-based fallback for now.")
        return None
    try:
        import joblib
        return joblib.load(path)
    except Exception as e:
        print(f"[WARN] Could not load model ({e}) — using rule-based fallback.")
        return None


# ---------------------------------------------------------------------
# Main bridge loop
# ---------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True, help="Serial port, e.g. COM5 or /dev/ttyUSB0")
    parser.add_argument("--demo-distance-km", type=float, default=5.0,
                         help="Fallback distance used when GPS has no fix / no real displacement")
    args = parser.parse_args()

    profiles = load_passenger_profiles(PASSENGER_PROFILES_CSV)
    model = load_model(MODEL_PATH)

    active_trips = {}     # uid -> {"time": datetime, "coords": (lat, lon) or None}
    passenger_count_today = 0

    try:
        ser = serial.Serial(args.port, BAUD_RATE, timeout=1)
    except serial.SerialException as e:
        print(f"[ERROR] Could not open serial port {args.port}: {e}")
        sys.exit(1)

    print(f"[OK] Connected to {args.port}. Waiting for tap/button events... (Ctrl+C to stop)")
    time.sleep(2)  # allow board to reset after serial connect

    try:
        while True:
            if ser.in_waiting == 0:
                continue

            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            print(f"[RX] {line}")
            parts = line.split(",")

            # --- Button: simulate extra passengers boarding elsewhere ---
            if parts[0] == "BTN":
                passenger_count_today += PASSENGERS_PER_BUTTON_PRESS
                print(f"  -> +{PASSENGERS_PER_BUTTON_PRESS} simulated passengers "
                      f"(today total: {passenger_count_today})")
                ser.write(f"INFO,+{PASSENGERS_PER_BUTTON_PRESS}_PAX\n".encode("utf-8"))
                continue

            # --- Tap event: TAP,<UID>,<LAT>,<LON> ---
            if parts[0] != "TAP" or len(parts) != 4:
                continue

            _, uid, lat_str, lon_str = parts
            uid = uid.upper()
            coords = None
            if lat_str != "NA" and lon_str != "NA":
                try:
                    coords = (float(lat_str), float(lon_str))
                except ValueError:
                    coords = None

            now = datetime.now()

            if uid not in active_trips:
                # First tap of this card -> boarding
                active_trips[uid] = {"time": now, "coords": coords}
                name = profiles.get(uid, f"Unknown-{uid}")
                print(f"  -> Boarding: {name} ({uid})")
                ser.write(b"BOARDED,TRIP_STARTED\n")
                continue

            # Second tap of this card -> exit
            trip = active_trips.pop(uid)
            distance_km, source = compute_distance_km(trip["coords"], coords, args.demo_distance_km)
            fare = round(BASE_FARE + RATE_PER_KM * distance_km, 2)

            passenger_count_today += 1
            level = predict_crowd_level(
                model,
                hour=now.hour,
                day_of_week=now.weekday(),
                distance_km=distance_km,
                passenger_count_today=passenger_count_today,
            )
            action = recommend_action(level)

            log_trip(TRIP_LOG_CSV, [
                uid, trip["time"].isoformat(), now.isoformat(),
                distance_km, source, fare, level, action["action_code"],
            ])

            response = f"RESULT,{fare},{level},{action['action_code']}\n"
            ser.write(response.encode("utf-8"))
            print(f"  -> Exit: fare=Rs{fare} ({source}, {distance_km}km), "
                  f"crowd={level}, action={action['message']}")

    except KeyboardInterrupt:
        print("\n[STOP] Shutting down bridge.")
    finally:
        ser.close()


if __name__ == "__main__":
    main()
