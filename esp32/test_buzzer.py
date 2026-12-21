from machine import Pin, PWM
from time import sleep

buzzer = PWM(Pin(25))           # D25

for freq in (500, 1000, 2000):  # 低音、中音、高音
    print("頻率", freq, "Hz")
    buzzer.freq(freq)           # 設定音高
    buzzer.duty_u16(32768)      # 50% 開關比例，會發聲
    sleep(1)

buzzer.duty_u16(0)              # 停止發聲
buzzer.deinit()
Pin(25, Pin.OUT).value(1)       # 閒置時維持高電位，低電平觸發的模組才不會一直叫