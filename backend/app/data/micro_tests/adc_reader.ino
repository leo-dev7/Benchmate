// BenchMate Micro-Test: ADC Live Reader
// Compatível com ESP32 Core v2.x e v3.x, Arduino Uno e Raspberry Pi Pico

#ifndef BENCHMATE_ADC_PIN
  #if defined(ESP32)
    #define BENCHMATE_ADC_PIN 34
  #elif defined(ARDUINO_ARCH_RP2040)
    #define BENCHMATE_ADC_PIN 26
  #else
    #define BENCHMATE_ADC_PIN A0
  #endif
#endif

void setup() {
  Serial.begin(115200);
  delay(400);
#if defined(ESP32)
  analogReadResolution(12);
  #if defined(ESP_ARDUINO_VERSION) && (ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 0))
    analogSetPinAttenuation(BENCHMATE_ADC_PIN, ADC_11db);
  #else
    analogSetAttenuation(ADC_11db);
  #endif
#elif defined(ARDUINO_ARCH_RP2040)
  analogReadResolution(12);
#endif
  Serial.println();
  Serial.print("[BenchMate] === ADC LIVE READER ON PIN ");
  Serial.print(BENCHMATE_ADC_PIN);
  Serial.println(" ===");
}

void loop() {
  int raw = analogRead(BENCHMATE_ADC_PIN);
#if defined(ESP32)
  int mv = analogReadMilliVolts(BENCHMATE_ADC_PIN);
#elif defined(ARDUINO_ARCH_RP2040)
  int mv = (int)((raw * 3300L) / 4095L);
#else
  int mv = (int)((raw * 5000L) / 1023L);
#endif
  Serial.print("ADC_SAMPLE=");
  Serial.print(raw);
  Serial.print(" mV=");
  Serial.println(mv);
  delay(250);
}
