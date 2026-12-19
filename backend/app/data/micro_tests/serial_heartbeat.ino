// BenchMate Micro-Test: Serial Heartbeat + Onboard LED Blink
// Compatível com ESP32 Core v2.x e v3.x, Arduino Uno e Raspberry Pi Pico

#if defined(ESP32)
  #ifndef LED_BUILTIN
    #define LED_BUILTIN 2
  #endif
#elif defined(ARDUINO_ARCH_RP2040)
  #ifndef LED_BUILTIN
    #define LED_BUILTIN 25
  #endif
#else
  #ifndef LED_BUILTIN
    #define LED_BUILTIN 13
  #endif
#endif

unsigned long counter = 0;

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  delay(400);
  Serial.println();
  Serial.println("[BenchMate] === SERIAL HEARTBEAT + BLINK TEST ===");
  Serial.print("[BenchMate] LED Pin: ");
  Serial.println(LED_BUILTIN);
#if defined(ESP32)
  #if defined(ESP_ARDUINO_VERSION) && (ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 0))
    Serial.println("[BenchMate] Core: ESP32 Arduino Core v3.x");
  #else
    Serial.println("[BenchMate] Core: ESP32 Arduino Core v2.x");
  #endif
#endif
}

void loop() {
  digitalWrite(LED_BUILTIN, (counter % 2 == 0) ? HIGH : LOW);
  Serial.print("[HEARTBEAT] tick=");
  Serial.print(counter++);
  Serial.print(" uptime_ms=");
  Serial.print(millis());
#if defined(ESP32)
  Serial.print(" free_heap=");
  Serial.print(ESP.getFreeHeap());
#endif
  Serial.println(" status=OK");
  delay(1000);
}
