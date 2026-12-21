from machine import Pin
from time import sleep

relay = Pin(13, Pin.OUT)      # D13，繼電器訊號腳

for i in range(3):
    print("輸出 1")
    relay.value(1)            # 送出高電位
    sleep(2)
    print("輸出 0")
    relay.value(0)            # 送出低電位
    sleep(2)