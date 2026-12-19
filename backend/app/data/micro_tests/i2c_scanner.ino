// BenchMate Micro-Test: I2C Bus Scanner
// Compatível com ESP32 Core v2.x e v3.x, Arduino Uno e Raspberry Pi Pico
#include <Wire.h>

void setup() {
  Serial.begin(115200);
  delay(400);
#if defined(ESP32)
  Wire.begin(21, 22);
#else
  Wire.begin();
#endif
  Serial.println();
  Serial.println("[BenchMate] === I2C SCANNER STARTED ===");
}

void loop() {
  byte error, address;
  int nDevices = 0;

  Serial.println("[I2C] Scanning bus 0x03..0x77...");
  for (address = 3; address < 120; address++) {
    Wire.beginTransmission(address);
    error = Wire.endTransmission();

    if (error == 0) {
      Serial.print("I2C device found at address 0x");
      if (address < 16) Serial.print("0");
      Serial.print(address, HEX);
      Serial.println(" !");
      nDevices++;
    } else if (error == 4) {
      Serial.print("[I2C] Unknown error at address 0x");
      if (address < 16) Serial.print("0");
      Serial.println(address, HEX);
    }
  }

  if (nDevices == 0) {
    Serial.println("[I2C] No I2C devices found (check SDA/SCL, 3.3V/5V and pull-ups).");
  } else {
    Serial.print("[I2C] Scan done. Total devices: ");
    Serial.println(nDevices);
  }
  delay(4000);
}
