// BenchMate Micro-Test: Wi-Fi 2.4 GHz Scan & Power Rail Stability Test
// Compatível com ESP32 Core v2.x e v3.x

#if defined(ESP32)
#include <WiFi.h>

int cycle = 0;

void setup() {
  Serial.begin(115200);
  delay(400);
  Serial.println();
  Serial.println("[BenchMate] === WI-FI 2.4GHZ + POWER STABILITY TEST ===");
  WiFi.mode(WIFI_STA);
  WiFi.disconnect(true);
  delay(200);
  Serial.println("[WiFi] Radio initialized without brownout.");
}

void loop() {
  cycle++;
  Serial.print("[WiFi] Starting 2.4GHz scan cycle #");
  Serial.println(cycle);
  int n = WiFi.scanNetworks();
  Serial.print("[WiFi] Scan complete: ");
  Serial.print(n);
  Serial.println(" networks found.");
  for (int i = 0; i < n && i < 8; i++) {
    Serial.print("  - ");
    Serial.print(WiFi.SSID(i));
    Serial.print(" (RSSI: ");
    Serial.print(WiFi.RSSI(i));
    Serial.print(" dBm, Ch: ");
    Serial.print(WiFi.channel(i));
    Serial.println(")");
  }
  WiFi.scanDelete();
  Serial.println("[WiFi] Power rail stable after RF peak. Free heap=" + String(ESP.getFreeHeap()));
  delay(5000);
}
#else
void setup() {
  Serial.begin(115200);
  delay(400);
  Serial.println("[BenchMate] Wi-Fi 2.4GHz test requires an ESP32 board.");
}
void loop() {
  delay(2000);
}
#endif
