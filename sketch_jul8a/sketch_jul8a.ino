// Data Collection Sketch for Traffic AI (ESP32 internal RTC)

#define LDR_PIN 34
#define TRIG_A 12
#define ECHO_A 13
#define TRIG_B 14
#define ECHO_B 27
#define LED_A 25
#define LED_B 26

int countA = 0;
int countB = 0;
bool vehicleA = false;
bool vehicleB = false;
bool timeSynced = false;

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_A, OUTPUT); pinMode(ECHO_A, INPUT);
  pinMode(TRIG_B, OUTPUT); pinMode(ECHO_B, INPUT);
  pinMode(LED_A, OUTPUT); pinMode(LED_B, OUTPUT);
  digitalWrite(LED_A, LOW); digitalWrite(LED_B, LOW);

  Serial.println("Timestamp,LaneA_Distance,LaneB_Distance,LDR,LaneA_Count,LaneB_Count");
}

void loop() {
  if (!timeSynced && Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.startsWith("TIME:")) {
      long ts = cmd.substring(5).toInt();
      struct timeval tv = { ts, 0 };
      settimeofday(&tv, NULL);
      timeSynced = true;
      Serial.println("TIME_SYNCED");
    }
  }

  float distA = readDistanceCM(TRIG_A, ECHO_A);
  float distB = readDistanceCM(TRIG_B, ECHO_B);
  int ldrValue = analogRead(LDR_PIN);

  if (distA > 0 && distA < 20) {
    if (!vehicleA) { vehicleA = true; countA++; }
  } else { vehicleA = false; }

  if (distB > 0 && distB < 20) {
    if (!vehicleB) { vehicleB = true; countB++; }
  } else { vehicleB = false; }

  char ts[20] = "0000-00-00 00:00:00";
  if (timeSynced) {
    time_t now;
    struct tm ti;
    time(&now);
    localtime_r(&now, &ti);
    strftime(ts, sizeof(ts), "%Y-%m-%d %H:%M:%S", &ti);
  }

  Serial.print(ts); Serial.print(",");
  Serial.print(distA); Serial.print(",");
  Serial.print(distB); Serial.print(",");
  Serial.print(ldrValue); Serial.print(",");
  Serial.print(countA); Serial.print(",");
  Serial.println(countB);

  bool isNight = (ldrValue < 2000);
  if (isNight) {
    digitalWrite(LED_A, distA > 0 && distA < 20 ? HIGH : LOW);
    digitalWrite(LED_B, distB > 0 && distB < 20 ? HIGH : LOW);
  } else {
    digitalWrite(LED_A, LOW);
    digitalWrite(LED_B, LOW);
  }

  delay(300);
}

float readDistanceCM(int trigPin, int echoPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  long duration = pulseIn(echoPin, HIGH, 30000);
  if (duration == 0) return -1;
  return duration * 0.0343 / 2.0;
}
