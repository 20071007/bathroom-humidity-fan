"""電腦端主程式：訂閱 MQTT、記錄資料、統計，並和固定定時器比較。"""
import json

import paho.mqtt.client as mqtt

import stats
import storage
import mqtt_config

BROKER_HOST = mqtt_config.BROKER_HOST
BROKER_PORT = mqtt_config.BROKER_PORT
TOPIC_SENSOR = "D1546674/aita/esp32/bathroom/sensor"
TOPIC_FAN = "D1546674/aita/esp32/bathroom/fan"
TOPIC_ALERT = "D1546674/aita/esp32/bathroom/alert"


def on_connect(client, userdata, flags, reason_code, properties):
    """連上 Broker 後訂閱三個 Topic。"""
    print(f"已連上 Broker（結果：{reason_code}）")
    client.subscribe([(TOPIC_SENSOR, 0), (TOPIC_FAN, 1), (TOPIC_ALERT, 1)])


def handle_sensor(payload, stamp):
    """處理感測資料：印出並寫入 readings.csv。格式不對就略過。"""
    try:
        data = json.loads(payload)
        temp = float(data["t"])
        humidity = float(data["h"])
        light = bool(data["light"])
    except (ValueError, KeyError, TypeError):
        print(f"收到格式不正確的資料：{payload}")
        return
    print(f"[{stamp}] 溫度 {temp:.1f}°C  濕度 {humidity:.1f}%  燈{'亮' if light else '滅'}")
    storage.append_row(storage.READINGS_FILE, [stamp, temp, humidity, light])


def on_message(client, userdata, msg):
    """收到訊息時依 Topic 分流處理。"""
    payload = msg.payload.decode("utf-8", errors="replace")
    stamp = storage.now_text()
    if msg.topic == TOPIC_SENSOR:
        handle_sensor(payload, stamp)
    elif msg.topic == TOPIC_FAN:
        if msg.retain:                       # 剛訂閱時收到的「保留訊息」只是目前狀態
            print(f"目前抽風機狀態：{payload}")
            return
        print(f"[{stamp}] 抽風機 {payload}")
        storage.append_row(storage.EVENTS_FILE, [stamp, "fan", payload])
    elif msg.topic == TOPIC_ALERT:
        print(f"[{stamp}] 警報：{payload}")
        storage.append_row(storage.EVENTS_FILE, [stamp, "alert", payload])


def listen():
    """連上 Broker 並持續接收資料，按 Ctrl+C 停止。"""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pc_D1546674_logger")
    client.on_connect = on_connect
    client.on_message = on_message
    client.username_pw_set(mqtt_config.BROKER_USER, mqtt_config.BROKER_PASSWORD)
    try:
        client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    except OSError as error:
        print(f"無法連線到 Broker（{error}），請確認 Mosquitto 已啟動。")
        return
    print("開始監聽，按 Ctrl+C 停止。")
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\n已停止監聽。")
    finally:
        client.disconnect()


def show_stats():
    """顯示統計並把結果存成 summary.json。"""
    readings = storage.load_rows(storage.READINGS_FILE)
    events = storage.load_rows(storage.EVENTS_FILE)
    if not readings and not events:
        print("目前沒有資料，請先用選項 1 收集一些資料。")
        return
    summary = stats.summarize(readings, events)
    print(f"感測資料筆數：{summary['samples']}")
    print(f"平均濕度：{summary['average_humidity']}%　最高濕度：{summary['max_humidity']}%")
    for day, minutes in summary["fan_minutes_by_day"].items():
        print(f"{day} 抽風機運轉 {minutes:.1f} 分鐘")
    for name, count in summary["alerts"].items():
        print(f"警報 {name}：{count} 次")
    if storage.save_summary(summary):
        print("統計已存到 data/summary.json")


def ask_number(prompt, cast=float):
    """反覆詢問直到使用者輸入合法的非負數字。

    prompt: 提示文字。
    cast: 轉換函式，float 或 int。
    """
    while True:
        text = input(prompt)
        try:
            value = cast(text)
        except ValueError:
            print("請輸入數字。")
            continue
        if value < 0:
            print("不能是負數。")
            continue
        return value


def compare_with_timer():
    """和固定定時器比較：定時器每天用多久，自動控制省了多少。"""
    events = storage.load_rows(storage.EVENTS_FILE)
    minutes_by_day = stats.daily_fan_minutes(events)
    if not minutes_by_day:
        print("還沒有完整的運轉紀錄（需要抽風機開過又關掉）。")
        return
    timer_minutes = ask_number("你原本定時器每次設幾分鐘？ ")
    uses_per_day = ask_number("平常一天洗澡幾次？ ", int)
    timer_total = timer_minutes * uses_per_day
    print(f"{'日期':<12}{'定時器':>8}{'自動':>8}{'省下':>8}")
    for day, actual in minutes_by_day.items():
        saved = timer_total - actual
        print(f"{day:<12}{timer_total:>8.1f}{actual:>8.1f}{saved:>8.1f}")


def main():
    """命令列選單。"""
    while True:
        print("\n=== 浴室濕度抽風機 ===")
        print("1. 即時監聽並記錄")
        print("2. 查看統計")
        print("3. 和固定定時器比較")
        print("4. 離開")
        choice = input("請選擇：").strip()
        if choice == "1":
            listen()
        elif choice == "2":
            show_stats()
        elif choice == "3":
            compare_with_timer()
        elif choice == "4":
            print("再見！")
            break
        else:
            print("請輸入 1 到 4。")


if __name__ == "__main__":
    main()