# 浴室濕度自動抽風機

GitHub：https://github.com/20071007/bathroom-humidity-fan

用 ESP32 偵測浴室濕度，在濕度過高時自動開抽風機、降下來就自動關，取代不準又容易忘記的定時器。

## 1. 使用者故事

身為**住在浴室沒有窗戶的房間的人**，
我希望**浴室濕度太高時抽風機自動開、濕度降下來就自動關**，
因為**定時器只能定開多久自己關、開的時間太短容易還留有積水或還是很潮濕、容易有霉味、但開的時間太長又太耗電、有時其實已經乾了但多開了很久**。

**現在的做法與問題：**
- 用定時器：設太短濕氣沒排乾淨，設太長浪費電。
- 靠自己記得開關：常常忘記，浴室就發霉。

## 2. 零件清單（BOM）與接線表

### 零件清單

| 零件 | 數量 | 用途 |
|---|---|---|
| ESP32-WROOM-32 開發板（CP2102 USB） | 1 | 主控，讀感測器、判斷、發 MQTT |
| DHT11 溫濕度感測器模組 | 1 | 感測濕度與溫度 |
| 光敏電阻 | 1 | 偵測浴室燈是否亮著（有人在使用） |
| 10 kΩ 電阻 | 1 | 光敏電阻分壓 |
| RGB LED（共陰、霧面 5 mm） | 1 | 狀態燈：綠＝乾爽、黃＝偏濕、紅＝抽風中 |
| 220 Ω 電阻 | 2 | LED 限流（紅、綠各一） |
| 1 路繼電器模組（5 V，高電位觸發） | 1 | 代表抽風機開關 |
| 無源蜂鳴器模組 MH-FMD | 1 | 警報聲 |
| 麵包板、杜邦線、Micro-USB 線 | 若干 | 接線與供電 |

> **安全說明：** 繼電器的負載端（藍色螺絲端子）**完全不接線、不接市電**，以「喀」一聲和指示燈代表抽風機動作。

### 接線表

| 零件 | 零件腳位 | ESP32 腳位 | 備註 |
|---|---|---|---|
| DHT11 | GND | GND | |
| DHT11 | DAT | GPIO4（D4） | |
| DHT11 | VCC | 3V3 | |
| 光敏電阻 | 一端 | 3V3 | |
| 光敏電阻 | 另一端 | GPIO36（VP） | 同一點再經 10 kΩ 接 GND（分壓） |
| 10 kΩ 電阻 | 一端 | GPIO36（VP） | 另一端接 GND |
| RGB LED | 紅腳 | GPIO16（RX2） | 串 220 Ω |
| RGB LED | 綠腳 | GPIO5（D5） | 串 220 Ω |
| RGB LED | 共用腳（最長） | GND | 藍腳不接 |
| 蜂鳴器 | VCC | 3V3 | |
| 蜂鳴器 | I/O | GPIO25（D25） | |
| 蜂鳴器 | GND | GND | |
| 繼電器 | VCC | VIN（5 V） | |
| 繼電器 | GND | GND | |
| 繼電器 | IN | GPIO13（D13） | 高電位觸發 |

## 3. 系統架構與爆炸圖

### 系統架構

![系統架構圖](docs/architecture.png)

資料流：感測器 → ESP32（讀取、判斷、控制）→ Wi-Fi → MQTT Broker（課堂提供的 mqtt.clearsky.idv.tw；開發測試時為本機 Mosquitto）→ 電腦端 Python（存 CSV、統計）與 Node-RED（儀表板）。

**重要設計：抽風機的開關由 ESP32 在本地判斷，不依賴網路。** Wi-Fi 或 Broker 斷線時控制照常運作。

### 控制邏輯

| 規則 | 說明 |
|---|---|
| 開抽風機 | 濕度 ≥ 90%；浴室燈亮著時提早到 ≥ 85% |
| 關抽風機 | 濕度 ≤ 80%（與開的門檻差 10，避免來回開關） |
| LED | 綠＝乾爽、黃＝偏濕且風扇未開、紅＝抽風機運轉中 |
| 連續運轉過久 | 超過 60 分鐘：蜂鳴器響、強制關閉、發出 `fan_timeout` 警報 |
| 感測器故障 | 連續 3 次讀不到：關風扇、蜂鳴器響、發出 `sensor_fail` 警報 |

> 以上為測試用門檻，正式使用時需依浴室實際濕度調整（`esp32/main.py` 最上方的常數）。
### 零件爆炸圖

![爆炸圖](docs/exploded_view.png)

## 4. MQTT Topic 設計

| Topic | 方向 | Payload | QoS | Retain | 頻率 |
|---|---|---|---|---|---|
|`D1546674/aita/esp32/bathroom/sensor`| ESP32 → Broker | `{"t":23,"h":69,"light":false}` | 0 | 否 | 每 10 秒 |
|`D1546674/aita/esp32/bathroom/fan`| ESP32 → Broker | `ON` / `OFF` | 1 | 是 | 狀態改變時 |
|`D1546674/aita/esp32/bathroom/alert`| ESP32 → Broker | `sensor_fail` / `fan_timeout` | 1 | 否 | 事件發生時 |

課堂 Broker 規定：Topic 第一段須等於 client_id、第二段為 aita，因此板子 client_id 為 D1546674；不符合規則的發佈會被 Broker 悄悄丟棄。（開發版 Topic 為 home/bathroom/...。）

訂閱者：電腦端 Python（三個 Topic 都訂閱）、Node-RED（三個 Topic 都訂閱）。

**QoS 與 Retain 的理由：**
- `sensor`：資料很頻繁，掉一筆沒關係，下一筆 10 秒後就來，所以用 QoS 0、不保留。
- `fan`：抽風機開關是重要事件，不能漏，用 QoS 1；加上 Retain，新連上的訂閱者馬上知道目前狀態。
- `alert`：警報不能漏，用 QoS 1；警報是事件，過期就沒意義，不保留。

### 失效處理

| 狀況 | 系統行為 |
|---|---|
| Wi-Fi 斷線 | ESP32 本地控制照常；每 30 秒嘗試重連 |
| Broker 連不到 | 同上；發佈失敗時不當掉，重連成功後補發抽風機目前狀態 |
| DHT11 讀不到 | 重試 3 次；連續失敗 3 輪：關風扇、蜂鳴器響、紅燈閃爍、發出 `sensor_fail` |
| 電腦端沒有資料檔 | 統計功能顯示提示，不當掉 |

## 5. 安裝與執行步驟

### 事前準備（只需做一次）

1. 安裝 [Mosquitto](https://mosquitto.org/)，在 `mosquitto.conf` 結尾加入：
   ```
   listener 1883 0.0.0.0
   allow_anonymous true
   ```
   重新啟動 Mosquitto 服務，並允許 Windows 防火牆的 TCP 1883 埠。
   > 此設定沒有加密也沒有帳密，**只在自己的家用 Wi-Fi 或手機熱點使用**。
2. 安裝 [Node-RED](https://nodered.org/)，並在「節點管理」安裝 `node-red-dashboard`。
3. 安裝 [uv](https://docs.astral.sh/uv/)。
4. ESP32 燒錄 MicroPython，並用 Thonny 連線。

### ESP32 端

1.複製 esp32/wifi_config.example.py 為 wifi_config.py，填入自己的 Wi-Fi 名稱與密碼，以及課堂 Broker 的網域、port、帳號與密碼（BROKER_IP、BROKER_PORT、BROKER_USER、BROKER_PASSWORD）。wifi_config.py 已列入 .gitignore，不會上傳。
2.複製 src/mqtt_config.example.py 為 src/mqtt_config.py，填入同一組 Broker 資訊（同樣已列入 .gitignore）。
3. 用 Thonny 把 `esp32/main.py` 與 `wifi_config.py` 存到 ESP32。
4. 執行 `main.py`。

### 電腦端

```
uv sync
uv run src/main.py
```

選單：1 即時監聽並記錄、2 查看統計、3 和固定定時器比較、4 離開。

### Node-RED 儀表板

1. 啟動 Node-RED（`node-red`），開啟 http://localhost:1880。
2. 選單 → 匯入 → 選 `node-red/flow.json` → 部署。
3. 開啟儀表板：http://localhost:1880/ui

## 6. 已知問題與未來改進

### 影片與繳交版本的差異

介紹影片錄製時，Broker 使用開發電腦上的 Mosquitto（Topic 為 `home/bathroom/...`，
斷線測試以停止本機 Mosquitto 服務示範）。繳交版本改為連線課堂提供的 Broker，
Topic 與 client_id 依該 Broker 規則調整為 `D1546674/aita/esp32/bathroom/...`。
感測、控制邏輯、失效處理與儀表板功能沒有變動。

**已知問題：**
- DHT11 只回傳整數，濕度誤差約 ±5%；溫度變化慢、誤差大，所以只用於監看與記錄，不參與控制。
- 門檻是固定值，梅雨季或夏天基準濕度高時可能誤判。
- 連續運轉超過上限被強制關閉後，濕度沒降到關閉門檻前不會自動重開。
- 浴室燈忘了關時，只會讓開風扇的門檻低 5%，不會讓風扇自己開。
- （僅使用本機 Mosquitto 時）手機熱點每次重連，電腦的 IP 可能改變，需要同步更新 `BROKER_IP`。
- 課堂 Broker 為明文 MQTT（無 TLS），帳密為課堂共用，僅適合課程用途。
- （使用本機 Mosquitto 時）電腦上的防毒軟體可能擋住 ESP32 連進 Mosquitto（開發時遇到過）。
- 課堂 Broker 上同一個 client_id 同時只能有一個連線，重複使用會互相踢線；發佈的 Topic 不符合 Broker 規則時會被悄悄丟棄。
- ESP32 沒有即時時鐘，時間戳記由電腦端接收時產生。
- 只控制抽風換氣，沒有暖風乾燥功能；實際安裝抽風機需處理市電，應由合格人員施作。

**未來改進：**
- 用溫濕度「上升速度」判斷洗澡，提早開風扇並減少季節影響。
- 開機時自動量測基準濕度，由程式自動校準門檻。
- 連續運轉逾時後，冷卻 10～15 分鐘再重試。
- 警報推送到手機。
- 加入超音波感測器偵測人是否進入浴室。
- 新增控制 Topic，從儀表板手動開關抽風機；Broker 啟用 TLS 與帳密。
- 控制暖風乾燥機。

## 7. 專案結構

```
README.md
slides/            簡報 PDF 與原始檔
video/demo.mp4     展示影片
src/               電腦端 Python（main.py、stats.py、storage.py）
esp32/             ESP32 程式（main.py、wifi_config.example.py、測試腳本）
node-red/flow.json Node-RED 儀表板
docs/              架構圖、爆炸圖、Topic 文件、測試案例
pyproject.toml, uv.lock
```

## 8. 參考資料與 AI 使用聲明

**參考資料：**
- 課程講義（MQTT 簡介、ESP32、DHT11、Node-RED）
- [MicroPython 文件](https://docs.micropython.org/)
- [paho-mqtt 文件](https://eclipse.dev/paho/files/paho.mqtt.python/html/)
- [Node-RED 文件](https://nodered.org/docs/)

**AI 使用聲明：**
本專案在Claude的協助下完成，用途包括:說明環境設定步驟,修改程式碼與協助除錯,ESP32板子的使用基礎問題,詢問終端機的操作,整理文件草稿,簡報基礎模板。各零件如何測試、執行與驗證、環境問題排除與最後的檢查由我本人完成，我了解程式碼的運作方式，並能說明功能。
