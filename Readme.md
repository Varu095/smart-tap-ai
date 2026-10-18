# 🚌 Smart Tap AI

### *Tap in. Tap out. Know the crowd before you board.*

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![C++](https://img.shields.io/badge/ESP32-C%2B%2B-00979D?logo=arduino&logoColor=white)
![Model](https://img.shields.io/badge/Model-Decision%20Tree-2e9e5b)
![Dashboard](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Status](https://img.shields.io/badge/Status-Prototype-f2c200)

**Smart Tap AI** is a prototype for **public bus optimization**. A passenger taps an RFID card when boarding and again when leaving. The system records the trip, works out the fare, and uses machine learning to predict how crowded a bus will be: 🟢 **LOW**, 🟡 **MEDIUM** or 🔴 **HIGH**.

---

## ✨ What it does

| | Feature | How |
|---|---|---|
| 💳 | **Tap in / tap out** | RC522 reader + RFID cards, one card = one trip |
| ↔️ | **Two-way trips** | Each card works in both directions (In → Out, then Out → In) |
| 💰 | **Fare per trip** | Fare shown on the LCD at tap out |
| 📟 | **Live display** | 16x2 I2C LCD shows the location and fare |
| 🧠 | **Crowd prediction** | Decision Tree predicts LOW / MEDIUM / HIGH |
| 📈 | **Dashboard** | Hour-by-hour line graph, coloured green / yellow / red, with hover for the time |
| 📝 | **Tap logging** | Every tap saved to `trip_log.csv` for a live passenger count |

---

## 🗺️ How it works

```
 💳 RFID card
     │  tap
     ▼
 📡 RC522 reader ──► 🧩 ESP32 DevKit V1 ──► 📟 I2C LCD
                          │  USB serial
                          ▼
                  📝 tap_logger.py ──► trip_log.csv
                                            │  passenger count
                                            ▼
        trips.csv ──► 🧠 Decision Tree ──► 📈 Streamlit dashboard
      (training data)                       LOW 🟢  MEDIUM 🟡  HIGH 🔴
```

**The model** predicts crowd level from four inputs: `hour`, `day_of_week`, `distance_km` and `passenger_count_today`.

---

## 🧰 Hardware

| Part | Purpose |
|---|---|
| ESP32 DevKit V1 | Brain of the tap reader |
| RC522 RFID module | Reads the cards |
| 16x2 LCD with I2C backpack | Shows location and fare |
| RFID cards (5) | One per demo route |
| Breadboard + jumper wires | Connections |

**Wiring used in the firmware**

| Module | Pin |
|---|---|
| RC522 SDA (SS) | GPIO 5 |
| RC522 RST | GPIO 4 |
| RC522 SCK / MISO / MOSI | GPIO 18 / 19 / 23 |
| LCD SDA / SCL | GPIO 21 / 22 |
| LCD I2C address | `0x27` |

---

## 🎫 The 5 demo cards

Each card holds one route and one fare, and works in both directions.

| Card | Tap In | Tap Out | Fare (₹) |
|---|---|---|---|
| 1 | Majestic | Bagaluru | 39 |
| 2 | Indiranagar | Majestic | 35 |
| 3 | Hebbal | Silk Board | 45 |
| 4 | Majestic | Malleshwaram | 18 |
| 5 | Shivajinagar | Yelahanka | 35 |

> The first 5 different cards tapped after a restart become Card 1 to 5, in order.

---

## 📂 Project structure

```
smart-tap-ai/
├── smart_tap_reader/        # ESP32 firmware (RFID + LCD + trips)
├── hardware_test/           # Hardware test sketch
├── dataset_generator.py     # Builds the synthetic dataset
├── trips.csv                # Training data
├── train_model.py           # Trains the Decision Tree
├── decision_tree_model.pkl  # Trained model
├── confusion_matrix.png     # Model evaluation
├── feature_importance.png   # Which inputs matter most
├── hardware_bridge.py       # Connects the ESP32 to the Python side
├── crowd_optimization.py    # Crowd / optimisation logic
├── tap_logger.py            # Saves taps to trip_log.csv
├── crowd_dashboard.py       # Streamlit crowd dashboard
└── requirements.txt
```

---

## 🚀 Quick start

**1. Install the packages**
```bash
pip install -r requirements.txt
```

**2. Flash the ESP32**
Open `smart_tap_reader` in the Arduino IDE, select **ESP32 Dev Module**, and upload.

**3. (Optional) Log live taps**
Close the Serial Monitor, then run:
```bash
python tap_logger.py        # or: python tap_logger.py COM5
```

**4. Launch the dashboard**
```bash
streamlit run crowd_dashboard.py
```
Pick a **Tap In** and **Tap Out** location, the day and a passenger count, then press **Enter**. Move the cursor along the line to see the crowd level at each hour.

---

## 📊 Model evaluation

| Confusion matrix | Feature importance |
|---|---|
| ![Confusion matrix](confusion_matrix.png) | ![Feature importance](feature_importance.png) |

---

## ⚠️ Honest notes

This is a **college prototype**, so please read the numbers with these limits in mind:

- 🧪 **Synthetic data:** the training data is generated, not real BMTC crowd measurements.
- 💳 **Demo cards:** the 5 cards stand in for locations, so no real bus is involved.
- 💰 **Demo fares:** fares are example values, not official BMTC fares.
- 📏 **Approximate distances:** stop distances are estimates, snapped to the distances the model was trained on.
- 💻 **Runs on the laptop:** the model runs in Python on a laptop, not on the ESP32.
- 🎚️ **Passenger count:** the dashboard has a manual **Demo** mode for showing all three levels, and a **Live** mode that counts taps from `trip_log.csv`.

---

## 🔭 Future scope

- 📍 Real GPS-based stop detection and distance
- 🚍 Real passenger data from buses
- 📱 A passenger-facing mobile view
- ☁️ Cloud sync so many buses report to one dashboard

---
<sub>Built as a major project. Tap responsibly. 🚌</sub>