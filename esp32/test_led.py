from machine import Pin, PWM
from time import sleep

red = Pin(16, Pin.OUT)             # RX2，紅燈
green = PWM(Pin(5), freq=5000)     # D5，綠燈（用 PWM 才能調暗）

GREEN_FULL = 65535                 # 綠燈全亮
GREEN_YELLOW = 6553                # 約 10%，混紅光才會呈現黃色


def show(state):
    """依狀態點亮 LED。

    state: "dry"（乾爽，綠）、"humid"（偏濕，黃）、"wet"（過濕，紅）、
           其他值（全熄）。
    """
    if state == "dry":
        red.value(0)
        green.duty_u16(GREEN_FULL)
    elif state == "humid":
        red.value(1)
        green.duty_u16(GREEN_YELLOW)
    elif state == "wet":
        red.value(1)
        green.duty_u16(0)
    else:
        red.value(0)
        green.duty_u16(0)


for s in ("dry", "humid", "wet", "off"):
    print("狀態：", s)
    show(s)
    sleep(2)