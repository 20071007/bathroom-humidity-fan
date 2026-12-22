"""資料存取模組：把感測資料與事件存成 CSV，統計結果存成 JSON。"""
import csv
import json
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
READINGS_FILE = DATA_DIR / "readings.csv"
EVENTS_FILE = DATA_DIR / "events.csv"
SUMMARY_FILE = DATA_DIR / "summary.json"

HEADERS = {
    "readings.csv": ["time", "t", "h", "light"],
    "events.csv": ["time", "kind", "value"],
}


def now_text():
    """回傳現在時間的文字，格式如 2026-12-22 10:30:00。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def append_row(path, row):
    """在 CSV 檔最後加一列；檔案不存在時會先建立並寫入標題列。

    path: 檔案路徑（Path 物件）。
    row: 要寫入的欄位 list。
    回傳 True 代表成功，False 代表失敗（錯誤只印出，不會讓程式當掉）。
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(HEADERS[path.name])
            writer.writerow(row)
        return True
    except OSError as error:
        print(f"寫入 {path.name} 失敗：{error}")
        return False


def load_rows(path):
    """讀取 CSV，回傳由 dict 組成的 list。

    path: 檔案路徑。
    檔案不存在時回傳空 list，所以沒有硬體、沒有資料時程式也能正常執行。
    """
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []
    except OSError as error:
        print(f"讀取 {path.name} 失敗：{error}")
        return []


def save_summary(summary):
    """把統計結果（dict）存成 JSON。成功回傳 True。"""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        return True
    except OSError as error:
        print(f"寫入 summary.json 失敗：{error}")
        return False


if __name__ == "__main__":
    print(f"資料夾：{DATA_DIR}")
    print(f"感測資料筆數：{len(load_rows(READINGS_FILE))}")
    print(f"事件筆數：{len(load_rows(EVENTS_FILE))}")