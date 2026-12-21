import dht
from machine import Pin
from time import sleep

sensor = dht.DHT11(Pin(4))   # Pin(4) 就是 GPIO4，板子上印的 D4

for i in range(5):
    sensor.measure()                 # 叫感測器量一次
    print(sensor.temperature(), sensor.humidity())   # 印出溫度、濕度
    sleep(2)                         # DHT11 兩次量測至少間隔 2 秒 