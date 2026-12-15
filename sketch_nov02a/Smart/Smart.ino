
#include <WiFi.h>
#include <ESP32Servo.h>

// =====================================
// Wi-Fi設定
// =====================================
const char* ssid = "TP-Link_7CC4";
const char* password = "YOUR_WIFI_PASSWORD";

// =====================================
// TCPサーバー
// =====================================
WiFiServer server(5000);
WiFiClient client;

// =====================================
// サーボ設定
// =====================================
Servo myServo;

const int SERVO_PIN = D1;

const int MIN_ANGLE = 90;
const int MAX_ANGLE = 270;
const int MIDDLE_ANGLE = 180;

// 現在の設定角度
int currentAngle = MIDDLE_ANGLE;

// =====================================
// TCP受信データ
// =====================================
String receiveData = "";


// =====================================
// サーボ制御
// =====================================
void moveServo(int angle) {

    // 可動範囲制限
    angle = constrain(angle, MIN_ANGLE, MAX_ANGLE);

    // 指定角度へ移動
    myServo.write(angle);

    delay(1000);

    // 中央位置へ戻す
    myServo.write(MIDDLE_ANGLE);

    currentAngle = angle;

    Serial.print("Servo Angle: ");
    Serial.println(currentAngle);
}


// =====================================
// コマンド処理
// =====================================
String processCommand(String command) {

    command.trim();

    Serial.print("Command: ");
    Serial.println(command);

    // OPEN
    if (command == "OPEN") {

        moveServo(MIN_ANGLE);

        return "あけた";
    }

    // CLOSE
    else if (command == "CLOSE") {

        moveServo(MAX_ANGLE);

        return "しめた";
    }

    // STATUS
    else if (command == "STATUS") {

        return "ANGLE:" + String(currentAngle);
    }

    // ANGLE指定
    else if (command.startsWith("ANGLE:")) {

        String value = command.substring(6);

        if (value.length() == 0) {
            return "ERROR: INVALID ANGLE";
        }

        for (int i = 0; i < value.length(); i++) {

            if (!isDigit(value[i])) {
                return "ERROR: INVALID ANGLE";
            }
        }

        int angle = value.toInt();

        if (angle < MIN_ANGLE || angle > MAX_ANGLE) {

            return "ERROR: ANGLE OUT OF RANGE";
        }

        moveServo(angle);

        return "ANGLE OK:" + String(currentAngle);
    }

    return "UNKNOWN COMMAND";
}


// =====================================
// 初期化
// =====================================
void setup() {

    Serial.begin(115200);

    // サーボ初期化
    myServo.setPeriodHertz(50);

    myServo.attach(SERVO_PIN, 500, 2500);

    myServo.write(MIDDLE_ANGLE);

    Serial.println("Servo Ready");

    // Wi-Fi接続
    WiFi.mode(WIFI_STA);

    WiFi.setSleep(false);

    WiFi.begin(ssid, password);

    Serial.println("WiFi Connecting...");

    while (WiFi.status() != WL_CONNECTED) {

        delay(500);

        Serial.print(".");
    }

    Serial.println();

    Serial.println("WiFi Connected!");

    Serial.print("IP Address: ");

    Serial.println(WiFi.localIP());

    // TCPサーバー開始
    server.begin();

    Serial.println("TCP Server Started");

    Serial.println("Port: 5000");
}


// =====================================
// メインループ
// =====================================
void loop() {

    // Wi-Fi切断確認
    if (WiFi.status() != WL_CONNECTED) {
        return;
    }

    // Pythonからの接続確認
    WiFiClient newClient = server.available();

    if (!newClient) {
        return;
    }

    client = newClient;

    receiveData = "";

    Serial.println("PC Connected!");

    // データ受信
    unsigned long timeout = millis();

    while (client.connected()) {

        // タイムアウト対策
        if (millis() - timeout > 5000) {
            break;
        }

        while (client.available()) {

            char c = client.read();

            timeout = millis();

            if (c == '\n') {

                receiveData.trim();

                if (receiveData.length() > 0) {

                    Serial.print("PC -> ESP32: ");

                    Serial.println(receiveData);

                    // コマンド処理
                    String response =
                        processCommand(receiveData);

                    // Pythonへ返信
                    client.println(response);

                    Serial.print("ESP32 -> PC: ");

                    Serial.println(response);
                }

                receiveData = "";

                // 1接続につき1コマンドを処理
                client.stop();

                Serial.println("PC Disconnected!");

                return;

            } else if (receiveData.length() < 64) {

                receiveData += c;
            }
        }

        delay(1);
    }

    // タイムアウトまたは切断
    client.stop();

    receiveData = "";

    Serial.println("Connection Closed");
}
