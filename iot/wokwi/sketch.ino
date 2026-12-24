/*
 * ForestFireGuard — Nœud capteur ESP32 (simulation Wokwi)
 *
 * Capteurs : DHT22 (température / humidité) + MQ-2 (gaz / fumée) + capteur de flamme infrarouge
 *            (+ interrupteur pour simuler une flamme) + anémomètre (potentiomètre, vent en km/h)
 * Actionneurs : LED verte / jaune / rouge + buzzer + écran LCD 16x2 (I2C)
 * Communication : MQTT (broker public) -> serveur FastAPI local
 *
 * Toutes les 2 s, l'ESP32 publie une mesure JSON sur  <TOPIC_BASE>/<DEVICE_ID>/data
 * et écoute le niveau de risque renvoyé par le serveur sur <TOPIC_BASE>/<DEVICE_ID>/risk.
 * Si le serveur ne répond pas, des règles locales prennent le relais.
 *
 * Commandes à distance (dashboard) reçues sur .../cmd, confirmées sur .../cmd_ack :
 * silence (buzzer coupé 5 min), test (toutes les LEDs 3 s), interval (1 à 20 s), reboot.
 *
 * Calibration : au démarrage, l'ESP32 mesure l'air propre et l'état « sans flamme ».
 * Ne pas toucher aux capteurs de gaz et de flamme pendant les premières secondes.
 */
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <LiquidCrystal_I2C.h>
#include "DHTesp.h"

// ---------- Identité du capteur ----------
// Chaque ESP32 doit avoir un identifiant différent : esp32-nord, esp32-sud ou esp32-est.
// Pour simuler un 2e ESP32 sur wokwi.com, ne changer que cette ligne.
const char* DEVICE_ID   = "esp32-nord";

// ---------- GPS (simulé) ----------
// Wokwi ne propose pas de module GPS : chaque capteur « lit » ici sa position, selon son
// DEVICE_ID. Avec un vrai module (ex. NEO-6M), seule la fonction readGps() changerait.
// Coordonnées approximatives, autour de la forêt d'Aïn Draham.
struct GpsPosition { const char* deviceId; double lat; double lng; };
const GpsPosition GPS_POSITIONS[] = {
  {"esp32-nord", 36.7950, 8.6900},
  {"esp32-sud",  36.7600, 8.6850},
  {"esp32-est",  36.7770, 8.7200},
};

// ---------- Configuration ----------
const char* WIFI_SSID   = "Wokwi-GUEST";
const char* WIFI_PASS   = "";
const char* MQTT_BROKER = "broker.hivemq.com";
const int   MQTT_PORT   = 1883;
// Doit correspondre à MQTT_TOPIC_BASE dans server/.env
const char* TOPIC_BASE  = "forestfireguard/souhir-ayari";

unsigned long sendIntervalMs = 2000;  // modifiable à distance (commande « interval »)
const unsigned long SERVER_TIMEOUT_MS = 10000;  // au-delà : règles locales

const unsigned long SILENCE_MS  = 5UL * 60 * 1000;
const unsigned long LED_TEST_MS = 3000;

// ---------- Broches ----------
const int DHT_PIN    = 15;
const int SMOKE_PIN  = 34;  // MQ-2 : sortie analogique AOUT (ADC1)
const int FLAME_PIN  = 32;  // capteur de flamme : sortie numérique DOUT
// Interrupteur « flamme » : dans Wokwi, le capteur de flamme n'a pas toujours de réglage
// cliquable ; l'interrupteur à droite simule une flamme détectée.
const int FLAME_SWITCH_PIN = 33;
const int WIND_PIN   = 35;  // anémomètre simulé par un potentiomètre (ADC1)
const float WIND_MAX_KMH = 100.0;
const float WIND_STRONG_KMH = 30.0;  // identique à WIND_STRONG dans server/app/risk.py
const int LED_GREEN  = 25;
const int LED_YELLOW = 26;
const int LED_RED    = 27;
const int BUZZER_PIN = 14;
// Écran LCD en I2C : SDA -> D21, SCL -> D22 (broches I2C par défaut de l'ESP32)
const int LCD_ADDRESS = 0x27;
const int LCD_COLS = 16;

DHTesp dht;
LiquidCrystal_I2C lcd(LCD_ADDRESS, LCD_COLS, 2);
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

char topicData[96];
char topicRisk[96];
char topicCmd[96];
char topicAck[96];

int serverLevel = -1;
unsigned long lastServerReply = 0;
unsigned long lastSend = 0;

int gasBaseline = 0;     // valeur brute du MQ-2 dans l'air propre (calibration)
int flameIdleLevel = 0;  // niveau de DOUT sans flamme (calibration)
bool buzzerOn = false;
int currentLevel = 0;            // niveau de risque affiché par les LEDs
bool silenced = false;           // buzzer coupé à distance
unsigned long silencedAt = 0;
bool ledTest = false;            // test des LEDs en cours
unsigned long ledTestAt = 0;
bool lcdSecondPage = false;  // la ligne 1 de l'écran alterne entre deux pages

// Règles de secours, identiques à celles du serveur (server/app/risk.py)
int localRiskLevel(float t, float h, float smoke, bool flame, float wind) {
  if (flame || smoke >= 60 || (t >= 50 && h <= 20)) return 2;
  if (smoke >= 30 || (t >= 35 && h <= 30) || t >= 50) {
    return wind >= WIND_STRONG_KMH ? 2 : 1;  // vent fort : propagation rapide
  }
  return 0;
}

// LEDs et buzzer. Appelée en continu : la fin d'un test ou du silence est appliquée aussitôt.
void updateActuators() {
  if (silenced && millis() - silencedAt >= SILENCE_MS) silenced = false;
  if (ledTest && millis() - ledTestAt >= LED_TEST_MS) ledTest = false;

  digitalWrite(LED_GREEN,  ledTest || currentLevel == 0);
  digitalWrite(LED_YELLOW, ledTest || currentLevel == 1);
  digitalWrite(LED_RED,    ledTest || currentLevel == 2);
  bool wantBuzzer = currentLevel == 2 && !silenced;
  if (wantBuzzer && !buzzerOn) tone(BUZZER_PIN, 1000);
  if (!wantBuzzer && buzzerOn) noTone(BUZZER_PIN);
  buzzerOn = wantBuzzer;
}

// Écrit une ligne complète : les espaces effacent l'ancien texte sans faire clignoter l'écran.
// L'écran ne connaît pas les accents : n'utiliser que des lettres simples.
void lcdLine(int row, const char* text) {
  char line[LCD_COLS + 1];
  snprintf(line, sizeof(line), "%-*s", LCD_COLS, text);
  lcd.setCursor(0, row);
  lcd.print(line);
}

// Ligne 1 : une mesure sur deux, "24.1C 58% F12%" puis "Vent:45 Feu:NON"
// Ligne 2 : "Risque: FAIBLE", ou "HorsLigne:FAIBLE" si le serveur ne répond plus
void showOnLcd(float t, float h, float smoke, bool flame, float wind, int level, bool serverOk) {
  char text[40];
  if (lcdSecondPage) {
    snprintf(text, sizeof(text), "Vent:%.0f Feu:%s", wind, flame ? "OUI" : "NON");
  } else {
    snprintf(text, sizeof(text), "%.1fC %.0f%% F%.0f%%", t, h, smoke);
  }
  lcdSecondPage = !lcdSecondPage;
  lcdLine(0, text);

  const char* label = level == 2 ? "ELEVE" : level == 1 ? "MODERE" : "FAIBLE";
  snprintf(text, sizeof(text), "%s%s", serverOk ? "Risque: " : "HorsLigne:", label);
  lcdLine(1, text);
}

// Mesure l'air propre et l'état « sans flamme », pour ne pas dépendre de l'échelle
// du capteur de gaz ni du sens (actif haut / bas) de la sortie du capteur de flamme.
void calibrateSensors() {
  long sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogRead(SMOKE_PIN);
    delay(50);
  }
  gasBaseline = sum / 20;
  flameIdleLevel = digitalRead(FLAME_PIN);
  Serial.printf("Calibration : gaz air propre = %d, flamme au repos = %d\r\n",
                gasBaseline, flameIdleLevel);
}

// Fumée en % : 0 dans l'air propre, 100 quand la sortie du MQ-2 est au maximum.
float readSmokePercent(int raw) {
  if (raw < gasBaseline) gasBaseline = raw;  // l'air est encore plus propre qu'au démarrage
  int range = max(4095 - gasBaseline, 1);
  return constrain((raw - gasBaseline) * 100.0 / range, 0.0, 100.0);
}

// Renvoie false si aucune position n'est connue pour ce capteur (comme un GPS sans signal).
bool readGps(double& lat, double& lng) {
  for (const GpsPosition& p : GPS_POSITIONS) {
    if (strcmp(p.deviceId, DEVICE_ID) == 0) {
      lat = p.lat;
      lng = p.lng;
      return true;
    }
  }
  return false;
}

void onCommand(JsonDocument& doc) {
  const char* command = doc["command"] | "";
  bool ok = true;
  bool reboot = false;
  if (strcmp(command, "silence") == 0) {
    silenced = true;
    silencedAt = millis();
  } else if (strcmp(command, "test") == 0) {
    ledTest = true;
    ledTestAt = millis();
  } else if (strcmp(command, "interval") == 0) {
    int seconds = doc["value"] | 0;
    ok = seconds >= 1 && seconds <= 20;
    if (ok) sendIntervalMs = seconds * 1000UL;
  } else if (strcmp(command, "reboot") == 0) {
    reboot = true;
  } else {
    ok = false;
  }
  Serial.printf("Commande <- %s : %s\r\n", command, ok ? "OK" : "refusee");

  JsonDocument ack;
  ack["id"] = doc["id"];
  ack["command"] = command;
  ack["ok"] = ok;
  char buffer[128];
  serializeJson(ack, buffer);
  mqtt.publish(topicAck, buffer);

  if (reboot) {
    delay(300);  // laisse partir la confirmation
    mqtt.disconnect();
    ESP.restart();
  }
}

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  bool isCommand = strcmp(topic, topicCmd) == 0;
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) return;
  if (isCommand) {
    onCommand(doc);
    return;
  }
  serverLevel = doc["level"] | -1;
  lastServerReply = millis();
  Serial.printf("Serveur -> risque %s (%d)\r\n", (const char*)(doc["label"] | "?"), serverLevel);
}

void connectWiFi() {
  Serial.print("Connexion WiFi");
  lcdLine(1, "Connexion WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print(".");
  }
  Serial.println(" OK");
}

void connectMqtt() {
  while (!mqtt.connected()) {
    String clientId = String("ffg-") + DEVICE_ID + "-" + String(random(0xffff), HEX);
    Serial.print("Connexion MQTT... ");
    lcdLine(1, "Connexion MQTT");
    if (mqtt.connect(clientId.c_str())) {
      mqtt.subscribe(topicRisk);
      mqtt.subscribe(topicCmd);
      Serial.println("OK");
    } else {
      Serial.printf("échec (%d), nouvel essai\r\n", mqtt.state());
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(FLAME_PIN, INPUT);
  pinMode(FLAME_SWITCH_PIN, INPUT_PULLDOWN);
  dht.setup(DHT_PIN, DHTesp::DHT22);
  lcd.init();
  lcd.backlight();
  lcdLine(0, "ForestFireGuard");
  lcdLine(1, "Calibration...");
  calibrateSensors();

  snprintf(topicData, sizeof(topicData), "%s/%s/data", TOPIC_BASE, DEVICE_ID);
  snprintf(topicRisk, sizeof(topicRisk), "%s/%s/risk", TOPIC_BASE, DEVICE_ID);
  snprintf(topicCmd, sizeof(topicCmd), "%s/%s/cmd", TOPIC_BASE, DEVICE_ID);
  snprintf(topicAck, sizeof(topicAck), "%s/%s/cmd_ack", TOPIC_BASE, DEVICE_ID);

  connectWiFi();
  mqtt.setServer(MQTT_BROKER, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  connectMqtt();
}

void loop() {
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();
  updateActuators();

  if (millis() - lastSend < sendIntervalMs) return;
  lastSend = millis();

  TempAndHumidity th = dht.getTempAndHumidity();
  if (dht.getStatus() != DHTesp::ERROR_NONE) {
    Serial.println("Erreur de lecture DHT22");
    return;
  }
  int gasRaw = analogRead(SMOKE_PIN);
  float smoke = readSmokePercent(gasRaw);
  bool flame = digitalRead(FLAME_PIN) != flameIdleLevel || digitalRead(FLAME_SWITCH_PIN) == HIGH;
  float wind = analogRead(WIND_PIN) * WIND_MAX_KMH / 4095.0;  // 0-4095 -> 0-100 km/h

  JsonDocument doc;
  doc["device_id"]   = DEVICE_ID;
  doc["temperature"] = round(th.temperature * 10) / 10.0;
  doc["humidity"]    = round(th.humidity * 10) / 10.0;
  doc["smoke"]       = round(smoke * 10) / 10.0;
  doc["flame"]       = flame;
  doc["wind"]        = round(wind * 10) / 10.0;
  double lat, lng;
  if (readGps(lat, lng)) {
    doc["lat"] = lat;
    doc["lng"] = lng;
  }
  char buffer[200];
  serializeJson(doc, buffer);
  mqtt.publish(topicData, buffer);
  Serial.printf("Envoi -> %s  (gaz brut %d)\r\n", buffer, gasRaw);

  // La dernière réponse date au moins de l'envoi précédent : on ajoute cet intervalle au délai
  bool serverOk = serverLevel >= 0 && millis() - lastServerReply < SERVER_TIMEOUT_MS + sendIntervalMs;
  currentLevel = serverOk ? serverLevel
                          : localRiskLevel(th.temperature, th.humidity, smoke, flame, wind);
  showOnLcd(th.temperature, th.humidity, smoke, flame, wind, currentLevel, serverOk);
}
