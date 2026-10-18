"""
Smart Tap AI - Crowd Prediction Dashboard
Run:   streamlit run crowd_dashboard.py   (from the folder that has the .pkl)
Needs: decision_tree_model.pkl (made by train_model.py) in the same folder.
Install once: pip install streamlit plotly pandas scikit-learn joblib
"""

import os
from datetime import datetime
from math import asin, cos, radians, sin, sqrt

import joblib
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

MODEL_PATH = "decision_tree_model.pkl"
LOG_PATH = "trip_log.csv"   # live tap log written by hardware_bridge.py

# Must match the feature names and order used in train_model.py
FEATURES = ["hour", "day_of_week", "distance_km", "passenger_count_today"]

LEVELS = ["LOW", "MEDIUM", "HIGH"]
SCORE = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
# LOW = green, MEDIUM = yellow, HIGH = red
COLOR = {"LOW": "#22a455", "MEDIUM": "#f2c200", "HIGH": "#e03131"}
TEXT_ON = {"LOW": "white", "MEDIUM": "#222", "HIGH": "white"}

# Locations used by the 5 cards. Coordinates are APPROXIMATE - replace them
# with the ones your project uses. Distance between the chosen Tap In and
# Tap Out is the straight-line (Haversine) distance, as in the fare logic.
LOCATIONS = {
    "Majestic":     (12.9767, 77.5713),
    "Bagaluru":     (13.1180, 77.6700),
    "Indiranagar":  (12.9719, 77.6412),
    "Hebbal":       (13.0358, 77.5970),
    "Silk Board":   (12.9177, 77.6228),
    "Malleshwaram": (13.0035, 77.5646),
    "Shivajinagar": (12.9857, 77.6057),
    "Yelahanka":    (13.1007, 77.5963),
}
NAMES = list(LOCATIONS)

# The model was trained only on these distances (from trips.csv), so the
# trip distance is snapped to the nearest one. Replace with your real
# stop-to-distance mapping from dataset_generator.py when you have it.
TRAINED_DISTANCES = [3.2, 4.6, 6.5, 6.7, 7.8, 11.3, 13.2, 14.5, 17.8, 21.0]
MAX_PASSENGERS = 115        # highest count seen in the training data

HOURS = list(range(5, 23))  # 5 AM to 10 PM (the hours in the training data)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]  # 0 = Monday


def distance_km(a, b):
    la1, lo1 = map(radians, LOCATIONS[a])
    la2, lo2 = map(radians, LOCATIONS[b])
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(h))


def model_distance(raw):
    return min(TRAINED_DISTANCES, key=lambda d: abs(d - raw))


def live_passenger_count():
    """Tap-ins recorded today in trip_log.csv (None if there is no log).
    The log is written by tap_logger.py."""
    if not os.path.exists(LOG_PATH):
        return None
    try:
        log = pd.read_csv(LOG_PATH)
    except Exception:
        return None
    if "event" in log.columns:
        log = log[log["event"] == "TAP_IN"]
    if "timestamp" in log.columns:
        t = pd.to_datetime(log["timestamp"], errors="coerce")
        return int((t.dt.date == datetime.now().date()).sum())
    return len(log)


def hour_label(h):
    return f"{(h - 1) % 12 + 1}:00 {'AM' if h < 12 else 'PM'}"


@st.cache_resource
def load_model():
    return joblib.load(MODEL_PATH)


def to_level(label):
    """Model output -> LOW / MEDIUM / HIGH.
    If your model predicts numbers, change the order in LEVELS to match
    how you encoded them in train_model.py."""
    if isinstance(label, str):
        return label.upper()
    return LEVELS[int(label)]


def predict_day(model, day, passengers, dist):
    df = pd.DataFrame({
        "hour": HOURS,
        "day_of_week": day,
        "distance_km": dist,
        "passenger_count_today": passengers,
    })
    preds = model.predict(df[FEATURES])
    df["level"] = [to_level(p) for p in preds]
    df["score"] = df["level"].map(SCORE)
    return df


def trip_chart(df):
    """One line graph for the chosen trip. Each line piece and dot is
    coloured by crowd level; hovering near the line shows time and level."""
    xs = [hour_label(h) for h in df["hour"]]
    sc = list(df["score"])
    lv = list(df["level"])

    fig = go.Figure()
    for lvl in LEVELS:  # light background bands
        s = SCORE[lvl]
        fig.add_hrect(y0=s - 0.5, y1=s + 0.5, fillcolor=COLOR[lvl],
                      opacity=0.07, line_width=0)

    for i in range(1, len(xs)):  # coloured line pieces
        fig.add_trace(go.Scatter(
            x=[xs[i - 1], xs[i]], y=[sc[i - 1], sc[i]], mode="lines",
            line=dict(color=COLOR[lv[i]], width=4),
            hoverinfo="skip", showlegend=False))

    fig.add_trace(go.Scatter(  # dots carry the hover text
        x=xs, y=sc, mode="markers", showlegend=False,
        marker=dict(size=11, color=[COLOR[l] for l in lv],
                    line=dict(color="white", width=1.5)),
        customdata=lv,
        hovertemplate="<b>%{x}</b><br>Crowd level: <b>%{customdata}</b>"
                      "<extra></extra>"))

    fig.update_layout(height=460, margin=dict(l=10, r=10, t=10, b=10),
                      hovermode="x", plot_bgcolor="white")
    fig.update_xaxes(categoryorder="array", categoryarray=xs,
                     showspikes=True, spikemode="across",
                     spikethickness=1, spikecolor="#888", spikedash="dot",
                     tickangle=-45)
    fig.update_yaxes(tickvals=[0, 1, 2], ticktext=LEVELS, range=[-0.5, 2.5],
                     showgrid=False)
    return fig


# ---------------------------------------------------------------- page
st.set_page_config(page_title="Smart Tap AI - Crowd Dashboard", layout="wide")
st.title("Smart Tap AI - Crowd Prediction Dashboard")
st.caption("Predicted crowd level for a trip, hour by hour")

try:
    model = load_model()
except Exception as e:
    st.error(f"Could not load {MODEL_PATH}. Run train_model.py first and keep "
             f"the .pkl in this folder.\n\n{e}")
    st.stop()

# ---------------------------------------------------------------- inputs
if "inputs" not in st.session_state:
    st.session_state.inputs = {"tap_in": "Majestic", "tap_out": "Bagaluru",
                               "day": datetime.now().weekday(),
                               "mode": "Demo (manual)",
                               "demo": 50}
cur = st.session_state.inputs

with st.sidebar:
    st.header("Inputs")
    with st.form("input_form"):
        tap_in = st.selectbox("Tap In location", NAMES,
                              index=NAMES.index(cur["tap_in"]))
        tap_out = st.selectbox("Tap Out location", NAMES,
                               index=NAMES.index(cur["tap_out"]))
        day_name = st.selectbox("Day of week", DAYS, index=cur["day"])
        mode = st.radio("Passenger count", ["Live from taps", "Demo (manual)"],
                        index=["Live from taps", "Demo (manual)"].index(cur["mode"]))
        demo = st.number_input("Demo passenger count (Demo mode only)",
                               min_value=0, max_value=MAX_PASSENGERS,
                               value=cur["demo"], step=5)
        entered = st.form_submit_button("Enter")

    if entered:
        if tap_in == tap_out:
            st.warning("Tap In and Tap Out must be different locations.")
        else:
            st.session_state.inputs = {"tap_in": tap_in, "tap_out": tap_out,
                                       "day": DAYS.index(day_name),
                                       "mode": mode, "demo": int(demo)}
    st.caption("Choose Tap In, Tap Out, day and passenger count, then press Enter.")

cur = st.session_state.inputs
raw_dist = distance_km(cur["tap_in"], cur["tap_out"])
dist = model_distance(raw_dist)

if cur["mode"] == "Live from taps":
    live = live_passenger_count()
    if live is None:
        st.warning(f"No {LOG_PATH} found yet, so the Demo count is being used.")
        passengers, source = cur["demo"], "Demo"
    else:
        passengers, source = live, "Live taps today"
else:
    passengers, source = cur["demo"], "Demo"
passengers = min(passengers, MAX_PASSENGERS)

df = predict_day(model, cur["day"], passengers, dist)

# ---------------------------------------------------------------- now
now_hour = min(max(datetime.now().hour, HOURS[0]), HOURS[-1])
now_lvl = df[df["hour"] == now_hour]["level"].iloc[0]

st.subheader(f"{cur['tap_in']} \u2192 {cur['tap_out']}  "
             f"({DAYS[cur['day']]})")
st.caption(f"Passengers so far today: {passengers} ({source}) | "
           f"model distance: {dist} km (straight-line estimate {raw_dist:.1f} km)")
st.markdown(
    f"""<div style="background:{COLOR[now_lvl]};color:{TEXT_ON[now_lvl]};
    display:inline-block;padding:10px 22px;border-radius:10px">
    Predicted crowd at {hour_label(now_hour)}:
    <b style="font-size:22px;margin-left:8px">{now_lvl}</b></div>""",
    unsafe_allow_html=True)

# ---------------------------------------------------------------- graph
st.subheader("Crowd level through the day")
st.markdown(
    "".join(
        f"<span style='background:{COLOR[l]};color:{TEXT_ON[l]};padding:3px 12px;"
        f"border-radius:12px;margin-right:8px;font-weight:600'>{l}</span>"
        for l in LEVELS),
    unsafe_allow_html=True)
st.caption("Move the cursor along the line to see the time and crowd level.")
st.plotly_chart(trip_chart(df), width="stretch", key="trip_chart")

st.caption("Predictions come from the Decision Tree classifier running on this "
           "laptop (not on the ESP32). Distances are approximate straight-line "
           "estimates and the training data is synthetic, so these levels "
           "demonstrate the prototype and are not real BMTC crowd "
           "measurements.")