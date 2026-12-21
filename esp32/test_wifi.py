import network
from time import sleep
import wifi_config          # 讀取剛才的設定檔

wlan = network.WLAN(network.STA_IF)   # 站台模式：ESP32 當成一般裝置連 Wi-Fi
wlan.active(True)
wlan.connect(wifi_config.SSID, wifi_config.PASSWORD)

for i in range(20):         # 最多等 20 秒
    if wlan.isconnected():
        break
    print("連線中...", i)
    sleep(1)

if wlan.isconnected():
    print("已連上，ESP32 的 IP：", wlan.ifconfig()[0])
else:
    print("連線失敗")