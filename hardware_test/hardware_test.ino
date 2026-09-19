/*
  Smart Tap AI - Bring-up test sketch (ESP32)
  Change TEST_MODE, upload, check Serial Monitor at 115200 baud.

  1 = LCD hello
  2 = RC522 card UID reader
  3 = Button + LEDs + buzzer
  4 = GPS raw NMEA (go near a window / outdoors)
*/
#define TEST_MODE 1

#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define SS_PIN 5
#define RST_PIN 4
#define BUZZER 25
#define LED_GREEN 26
#define LED_RED 27
#define BTN 32
#define GPS_RX 16   // ESP32 RX2  <- GPS TX
#define GPS_TX 17

LiquidCrystal_I2C lcd(0x27, 16, 2);   // try 0x3F if blank
MFRC522 rfid(SS_PIN, RST_PIN);
HardwareSerial GPSSerial(2);

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BTN, INPUT_PULLUP);

#if TEST_MODE == 1
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("Smart Tap AI");
  lcd.setCursor(0, 1);
  lcd.print("LCD OK");
#elif TEST_MODE == 2
  SPI.begin();
  rfid.PCD_Init();
  Serial.println("Tap a card...");
#elif TEST_MODE == 4
  GPSSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  Serial.println("Reading GPS...");
#else
  Serial.println("Press the button...");
#endif
}

void loop() {
#if TEST_MODE == 2
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;
  Serial.print("UID: ");
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) Serial.print("0");
    Serial.print(rfid.uid.uidByte[i], HEX);
  }
  Serial.println();
  rfid.PICC_HaltA();
  delay(1000);
#elif TEST_MODE == 3
  if (digitalRead(BTN) == LOW) {
    digitalWrite(LED_GREEN, HIGH);
    digitalWrite(LED_RED, HIGH);
    tone(BUZZER, 2000, 150);
    Serial.println("Button pressed");
    delay(300);
    digitalWrite(LED_GREEN, LOW);
    digitalWrite(LED_RED, LOW);
  }
#elif TEST_MODE == 4
  while (GPSSerial.available()) Serial.write(GPSSerial.read());
#endif
}
