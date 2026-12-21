from machine import ADC, Pin
from time import sleep

ldr = ADC(Pin(36))             # GPIO36，板子上印 VP
ldr.atten(ADC.ATTN_11DB)       # 讓它能量到 0～3.3V 的完整範圍

for i in range(20):
    print(ldr.read())          # 讀值 0～4095，越亮越大
    sleep(0.5)