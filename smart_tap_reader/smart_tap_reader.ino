/*
  Smart Tap AI - ESP32 firmware (1x RC522 + NEO-6M + LCD + button)

  Board -> laptop:  TAP,<UID>,<LAT>,<LON>     (LAT/LON = NA if no fix)
                    BTN
  Laptop -> board:  BOARDED,TRIP_STARTED
                    RESULT,<fare>,<level>,<action>
                    INFO,<text>
                    ERR,<text>

  Pins: RC522 SCK18 MOSI23 MISO19 SS5 RST4 | LCD SDA21 SCL22
        GPS TX->16 RX->17 | Buzzer25 | Green26 | Red27 | Button32
*/
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <TinyGPSPlus.h>

#define SS_PIN 5
#define RST_PIN 4
#define BUZZER 25
#define LED_GREEN 26
#define LED_RED 27
#define BTN 32
#define GPS_RX 16
#define GPS_TX 17

#define TAP_COOLDOWN_MS 2000
#define BTN_DEBOUNCE_MS 250
#define MSG_HOLD_MS 4000

LiquidCrystal_I2C lcd(0x27, 16, 2);   // try 0x3F if blank
MFRC522 rfid(SS_PIN, RST_PIN);
TinyGPSPlus gps;
HardwareSerial GPSSerial(2);

String lastUid = "";
unsigned long lastTapMs = 0;
unsigned long lastBtnMs = 0;
unsigned long msgUntil = 0;
String rxLine = "";

void show(const String &l1, const String &l2) {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print(l1.substring(0, 16));
  lcd.setCursor(0, 1);
  lcd.print(l2.substring(0, 16));
  msgUntil = millis() + MSG_HOLD_MS;
}

void idleScreen() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Smart Tap AI");
  lcd.setCursor(0, 1);
  lcd.print("Tap your card");
  msgUntil = 0;
}

void beep(int ms) { tone(BUZZER, 2000, ms); }

void handleLine(String line) {
  line.trim();
  if (line.length() == 0) return;

  int c1 = line.indexOf(',');
  String cmd = (c1 < 0) ? line : line.substring(0, c1);
  String rest = (c1 < 0) ? "" : line.substring(c1 + 1);

  if (cmd == "BOARDED") {
    digitalWrite(LED_GREEN, HIGH);
    beep(150);
    show("Boarded!", "Tap out to exit");
  } else if (cmd == "RESULT") {
    // fare,level,action
    int a = rest.indexOf(',');
    int b = rest.indexOf(',', a + 1);
    String fare = rest.substring(0, a);
    String level = rest.substring(a + 1, b);
    String action = rest.substring(b + 1);
    digitalWrite(LED_GREEN, LOW);
    digitalWrite(LED_RED, level == "HIGH" ? HIGH : LOW);
    beep(400);
    show("Fare Rs" + fare, level + " " + action);
  } else if (cmd == "INFO") {
    beep(60);
    show("Extra pax added", rest);
  } else if (cmd == "ERR") {
    digitalWrite(LED_RED, HIGH);
    beep(600);
    show("Error", rest);
  }
}

void setup() {
  Serial.begin(115200);
  GPSSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  pinMode(BUZZER, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BTN, INPUT_PULLUP);
  SPI.begin();
  rfid.PCD_Init();
  lcd.init();
  lcd.backlight();
  idleScreen();
}

void loop() {
  // Keep GPS parser fed
  while (GPSSerial.available()) gps.encode(GPSSerial.read());

  // Revert LCD/LEDs to idle after message hold time
  if (msgUntil && millis() > msgUntil) {
    digitalWrite(LED_RED, LOW);
    digitalWrite(LED_GREEN, LOW);
    idleScreen();
  }

  // Button -> simulate extra passengers
  if (digitalRead(BTN) == LOW && millis() - lastBtnMs > BTN_DEBOUNCE_MS) {
    lastBtnMs = millis();
    Serial.println("BTN");
  }

  // RFID tap
  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {
    String uid = "";
    for (byte i = 0; i < rfid.uid.size; i++) {
      if (rfid.uid.uidByte[i] < 0x10) uid += "0";
      uid += String(rfid.uid.uidByte[i], HEX);
    }
    uid.toUpperCase();
    rfid.PICC_HaltA();

    // Debounce: ignore the same card within cooldown
    if (!(uid == lastUid && millis() - lastTapMs < TAP_COOLDOWN_MS)) {
      lastUid = uid;
      lastTapMs = millis();
      String lat = "NA", lon = "NA";
      if (gps.location.isValid()) {
        lat = String(gps.location.lat(), 6);
        lon = String(gps.location.lng(), 6);
      }
      Serial.println("TAP," + uid + "," + lat + "," + lon);
    }
  }

  // Replies from laptop
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') {
      handleLine(rxLine);
      rxLine = "";
    } else {
      rxLine += ch;
    }
  }
}
