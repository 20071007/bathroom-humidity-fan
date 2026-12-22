"""統計模組：平均、最大值（遞迴）、抽風機運轉時間、警報次數。"""
from datetime import datetime

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def to_numbers(rows, key):
    """從資料列中取出某一欄，轉成數字 list，格式不對的列會略過。

    rows: 由 dict 組成的 list。
    key: 欄位名稱，例如 "h"。
    """
    numbers = []
    for row in rows:
        try:
            numbers.append(float(row[key]))
        except (KeyError, ValueError):
            continue
    return numbers


def average(values):
    """回傳平均值；list 是空的時回傳 None。"""
    if not values:
        return None
    return sum(values) / len(values)


def find_max(values):
    """用遞迴找出 list 裡的最大值；list 是空的時回傳 None。

    做法：把 list 切成左右兩半，各自找最大值，再比較兩邊。
    終止條件：list 只剩一個元素時，直接回傳它。
    每次遞迴都讓 list 縮小一半，所以一定會走到只剩一個元素，不會無限遞迴。
    """
    if not values:
        return None
    if len(values) == 1:                     # 終止條件
        return values[0]
    middle = len(values) // 2
    left = find_max(values[:middle])         # 左半邊
    right = find_max(values[middle:])        # 右半邊
    return left if left >= right else right


def daily_fan_minutes(events):
    """把「ON → OFF」配成一段運轉時間，算出每天運轉多少分鐘。

    events: 事件資料列（dict，欄位 time、kind、value）。
    回傳 dict：{"2026-12-22": 12.5, ...}。只有 ON 沒有 OFF 的不計入。
    """
    minutes_by_day = {}
    start = None
    for event in events:
        if event.get("kind") != "fan":
            continue
        try:
            moment = datetime.strptime(event["time"], TIME_FORMAT)
        except (KeyError, ValueError):
            continue
        if event.get("value") == "ON":
            start = moment
        elif event.get("value") == "OFF" and start is not None:
            day = start.strftime("%Y-%m-%d")
            minutes = (moment - start).total_seconds() / 60
            minutes_by_day[day] = minutes_by_day.get(day, 0) + minutes
            start = None
    return minutes_by_day


def count_alerts(events):
    """統計各種警報發生幾次，回傳 dict，例如 {"fan_timeout": 1}。"""
    counts = {}
    for event in events:
        if event.get("kind") == "alert":
            name = event.get("value", "unknown")
            counts[name] = counts.get(name, 0) + 1
    return counts


def summarize(readings, events):
    """整合所有統計，回傳 dict（可直接存成 JSON）。"""
    humidity = to_numbers(readings, "h")
    avg = average(humidity)
    return {
        "samples": len(humidity),
        "average_humidity": round(avg, 1) if avg is not None else None,
        "max_humidity": find_max(humidity),
        "fan_minutes_by_day": daily_fan_minutes(events),
        "alerts": count_alerts(events),
    }


if __name__ == "__main__":
    # 簡單自我測試，不需要硬體
    sample = [66.0, 70.0, 92.0, 81.0, 75.0]
    print(f"平均：{average(sample):.1f}，最大值：{find_max(sample)}")