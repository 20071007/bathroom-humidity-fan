"""浴室濕度自動抽風機：ESP32 主程式。

讀取 DHT11 濕度與光敏電阻，在本地決定抽風機（繼電器）開關，
並把資料用 MQTT 傳給電腦。網路斷線時控制邏輯照常運作。
"""
import json
import network
import dht
from time import sleep, sleep_ms, ticks_ms, ticks_diff
from machine import Pin, PWM, ADC
from umqtt.simple import MQTTClient, MQTTException
import wifi_config

# ---- 可調整的設定（浴室實測後再修改） ----
HUMID_ON = 90
HUMID_WARN = 85
HUMID_OFF = 80
LIGHT_ON_THRESHOLD = 2500   # 光敏電阻讀值大於此視為「燈亮」
FAN_MAX_SECONDS = 3600  # 連續運轉上限（秒），展示時可暫時改成 60
SENSOR_FAIL_LIMIT = 3    # 連續讀不到幾次視為感測器故障
SAMPLE_INTERVAL = 2      # 每幾秒量一次（DHT11 至少 2 秒）
PUBLISH_INTERVAL = 10    # 每幾秒發佈一次感測資料
RECONNECT_SECONDS = 30   # 斷線後每幾秒重連一次

TOPIC_SENSOR = b"D1546674/aita/esp32/bathroom/sensor"
TOPIC_FAN = b"D1546674/aita/esp32/bathroom/fan"
TOPIC_ALERT = b"D1546674/aita/esp32/bathroom/alert"

GREEN_FULL = 65535       # 綠燈全亮
GREEN_YELLOW = 6553      # 約 10%，混紅光呈現黃色
BUZZER_IDLE = 65535      # 蜂鳴器閒置時維持高電位（低電平觸發的模組才不會響）

# ---- 硬體 ----
sensor = dht.DHT11(Pin(4))
ldr = ADC(Pin(36))
ldr.atten(ADC.ATTN_11DB)
relay = Pin(13, Pin.OUT, value=0)
red = Pin(16, Pin.OUT)
green = PWM(Pin(5), freq=5000)
buzzer = PWM(Pin(25), freq=2000, duty_u16=BUZZER_IDLE)

client = None            # MQTT 連線；None 代表目前沒連上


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
            sleep(2)
    return None


def decide_fan(fan_on, humidity, light_on):
    """依濕度與燈光決定抽風機該不該開。

    fan_on: 目前抽風機是否在運轉。
    humidity: 目前濕度。
    light_on: 浴室燈是否亮著。
    回傳 True 代表該開，False 代表該關。
    """
    if fan_on:
        return humidity > HUMID_OFF      # 要降到 75 以下才關（遲滯）
    threshold = HUMID_WARN if light_on else HUMID_ON
    return humidity >= threshold


def led_state(fan_on, humidity):
    """依狀態回傳燈號名稱：wet（紅）、humid（黃）、dry（綠）。"""
    if fan_on:
        return "wet"
    if humidity >= HUMID_WARN:
        return "humid"
    return "dry"


def show_led(state):
    """點亮對應的燈。state 可為 dry、humid、wet、error（紅燈閃爍）或其他（全熄）。"""
    if state == "dry":
        red.value(0)
        green.duty_u16(GREEN_FULL)
    elif state == "humid":
        red.value(1)
        green.duty_u16(GREEN_YELLOW)
    elif state == "wet":
        red.value(1)
        green.duty_u16(0)
    elif state == "error":
        green.duty_u16(0)
        red.value(0 if red.value() else 1)
    else:
        red.value(0)
        green.duty_u16(0)


def beep(times=3):
    """蜂鳴器連響 times 次。"""
    for _ in range(times):
        buzzer.duty_u16(32768)
        sleep_ms(200)
        buzzer.duty_u16(BUZZER_IDLE)
        sleep_ms(200)


def connect_wifi(timeout=15):
    """連接 Wi-Fi，最多等 timeout 秒。成功回傳 True。"""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        try:
            # 先結束上一次尚未完成的連線嘗試，避免 Wifi Internal State Error
            wlan.disconnect()
            wlan.connect(wifi_config.SSID, wifi_config.PASSWORD)
        except OSError:
            # Wi-Fi 狀態異常時視為連線失敗，交給主迴圈稍後重試，程式不中止
            return False
        for _ in range(timeout):
            if wlan.isconnected():
                break
            sleep(1)
    return wlan.isconnected()


def connect_broker():
    """連接 MQTT Broker。成功回傳 MQTTClient，失敗回傳 None。"""
    try:
        c = MQTTClient("D1546674", wifi_config.BROKER_IP,
               port=wifi_config.BROKER_PORT,
               user=wifi_config.BROKER_USER,
               password=wifi_config.BROKER_PASSWORD, keepalive=60)
        c.connect()
        return c
    except (OSError, MQTTException):
        return None


def send(topic, payload, qos=0, retain=False):
    """發佈 MQTT 訊息。失敗時把連線標記為斷線，回傳 False。"""
    global client
    if client is None:
        return False
    try:
        client.publish(topic, payload, retain=retain, qos=qos)
        return True
    except (OSError, MQTTException):
        client = None
        return False


def publish_fan(fan_on):
    """發佈抽風機狀態（QoS 1、保留）。"""
    send(TOPIC_FAN, b"ON" if fan_on else b"OFF", qos=1, retain=True)


def main():
    """主迴圈：量測、決策、控制、發佈。"""
    global client
    fan_on = False
    fan_start = 0
    timeout_lock = False
    fail_count = 0
    sensor_alerted = False
    last_publish = ticks_ms()
    last_try = ticks_ms()

    show_led("dry")
    if connect_wifi():
        client = connect_broker()
    print("Broker 連線：", client is not None)
    publish_fan(fan_on)

    try:
        while True:
            now = ticks_ms()
            result = read_dht()
            light_on = ldr.read() > LIGHT_ON_THRESHOLD

            if result is None:                      # 感測器讀不到
                fail_count += 1
                if fail_count >= SENSOR_FAIL_LIMIT:
                    if fan_on:
                        fan_on = False
                        relay.value(0)
                        publish_fan(fan_on)
                    if not sensor_alerted:
                        beep(5)
                        send(TOPIC_ALERT, b"sensor_fail", qos=1)
                        sensor_alerted = True
                    show_led("error")
            else:
                fail_count = 0
                sensor_alerted = False
                t, h = result

                if timeout_lock and h <= HUMID_OFF:
                    timeout_lock = False
                want_on = decide_fan(fan_on, h, light_on) and not timeout_lock

                if fan_on and ticks_diff(now, fan_start) > FAN_MAX_SECONDS * 1000:
                    want_on = False                 # 連續運轉過久，強制關
                    timeout_lock = True
                    beep(3)
                    send(TOPIC_ALERT, b"fan_timeout", qos=1)

                if want_on != fan_on:
                    fan_on = want_on
                    relay.value(1 if fan_on else 0)
                    fan_start = now
                    publish_fan(fan_on)
                show_led(led_state(fan_on, h))

                if ticks_diff(now, last_publish) >= PUBLISH_INTERVAL * 1000:
                    last_publish = now
                    payload = json.dumps({"t": t, "h": h, "light": light_on})
                    send(TOPIC_SENSOR, payload)
                    print("t=%d h=%d light=%s fan=%s" % (t, h, light_on, fan_on))

            if client is None and ticks_diff(now, last_try) >= RECONNECT_SECONDS * 1000:
                last_try = now
                if connect_wifi(5):
                    client = connect_broker()
                    if client is not None:
                        publish_fan(fan_on)         # 重連後補發目前狀態
            sleep(SAMPLE_INTERVAL)
    finally:
        relay.value(0)                              # 程式中斷時確保抽風機關閉
        show_led("off")


if __name__ == "__main__":
    main()