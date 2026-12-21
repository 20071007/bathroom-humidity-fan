import network
import json
import dht
from time import sleep
from machine import Pin, ADC
from umqtt.simple import MQTTClient
import wifi_config

TOPIC_SENSOR = b"home/bathroom/sensor"
LIGHT_ON_THRESHOLD = 2500          # 暫定值，之後在浴室實測再調

sensor = dht.DHT11(Pin(4))
ldr = ADC(Pin(36))
ldr.atten(ADC.ATTN_11DB)


def read_dht(retries=3):
    """讀取 DHT11，失敗會等 2 秒重試。

    retries: 最多嘗試幾次。
    回傳 (溫度, 濕度)；全部失敗回傳 None。
    """
    for _ in range(retries):
        try:
            sensor.measure()
            return sensor.temperature(), sensor.humidity()
        except OSError:
            sleep(2)               # DHT11 兩次量測至少間隔 2 秒
    return None


# 1. 連 Wi-Fi
wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(wifi_config.SSID, wifi_config.PASSWORD)
for i in range(20):
    if wlan.isconnected():
        break
    sleep(1)
print("Wi-Fi：", wlan.isconnected(), wlan.ifconfig()[0])

# 2. 連 Broker
client = MQTTClient("esp32-bathroom", wifi_config.BROKER_IP,
                    port=wifi_config.BROKER_PORT)
client.connect()
print("已連上 Broker")

# 3. 每 5 秒量一次並發佈，共 6 次
for i in range(6):
    result = read_dht()
    if result is None:
        print("DHT11 讀取失敗，這次略過")
    else:
        t, h = result
        data = {"t": t, "h": h, "light": ldr.read() > LIGHT_ON_THRESHOLD}
        payload = json.dumps(data)
        client.publish(TOPIC_SENSOR, payload)   # 預設 QoS 0、不保留
        print("已發佈：", payload)
    sleep(5)

client.disconnect()
print("結束")