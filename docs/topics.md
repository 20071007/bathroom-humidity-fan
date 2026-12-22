\# MQTT Topic 規劃表



Topic 前綴：`D1546674/aita/esp32/bathroom`（課堂 Broker 規定：第一段須等於 client_id、第二段為 `aita`；開發階段使用本機 Mosquitto，前綴為 `home/bathroom`）。Broker：課堂 Broker `mqtt.clearsky.idv.tw`，埠 1883，明文 MQTT。



| Topic | 方向 | Payload 範例 | QoS | Retain | 說明 |

|---|---|---|---|---|---|

|`D1546674/aita/esp32/bathroom/sensor`| ESP32 發布，Python 與 Node-RED 訂閱 | `{"t":26,"h":72,"light":true}` | 0 | 否 | 每 10 秒回報溫度、濕度、浴室燈是否亮 |

|`D1546674/aita/esp32/bathroom/fan`| ESP32 發布，Python 與 Node-RED 訂閱 | `ON` 或 `OFF` | 1 | 是 | 抽風機（繼電器）狀態改變時才發布 |

|`D1546674/aita/esp32/bathroom/alert`| ESP32 發布，Python 與 Node-RED 訂閱 | `sensor\_fail`、`fan\_timeout` | 1 | 否 | 異常事件：感測器讀取失敗、抽風連續運轉過久 |



\## Payload 欄位



\- `t`：溫度（°C，DHT11 為整數）

\- `h`：相對濕度（%，DHT11 為整數）

\- `light`：浴室燈是否亮（`true` 代表有人使用）



\## 設計理由



\### QoS



\- `sensor` 用 QoS 0：每 10 秒就有新值，掉一筆沒有影響，這是最省資源的選擇。

\- `fan` 與 `alert` 用 QoS 1：狀態變化與異常事件不能遺失，QoS 1 保證至少送達一次。收到重複的 `ON` 不會造成錯誤。



\### Retain



\- `sensor` 不 retain：舊的讀值留在 Broker 上，Dashboard 一開啟會看到過期數字，誤以為是現在的濕度。

\- `fan` 要 retain：它是「目前狀態」，Broker 記住最後一次，Dashboard 剛開啟就能知道抽風機現在是開或關。

\- `alert` 不 retain：它是「發生過的事件」，不是目前狀態，保留舊警報會誤導。



\### 斷線時的行為



「要不要開抽風機」由 ESP32 自己依門檻判斷，不依賴網路。Wi-Fi 或 Broker 斷線時，控制照常運作，只有回報暫時送不出去。

