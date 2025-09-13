import os
import alarm
import time
import board
import adafruit_mcp9808

import ipaddress
import ssl
import wifi
import socketpool
import adafruit_requests
import gc

import adafruit_io.adafruit_io
import adafruit_minimqtt.adafruit_minimqtt as MQTT

from adafruit_magtag.magtag import MagTag

# from micropython import const

import microcontroller
import binascii
import struct

import neopixel
import watchdog

# Get our username, key and desired timezone
AIO_USERNAME = os.getenv("ADAFRUIT_IO_USERNAME")
AIO_KEY = os.getenv("ADAFRUIT_IO_KEY")
TZ = os.getenv("TZ")

UPDATE_DELAY_TIME = 180

TEMP_POSITION = 0
TEMP_WIDTH = 4


def do_first_time():
    magtag.set_text(CPU_ID)
    store_temp_in_sleep(0.0)


def do_every_time():
    # progress_bar = ProgressBar(4, board.D1)
    # progress_bar.set_progress(1)

    connect_to_wifi()

    # Initialize the requests library
    pool = socketpool.SocketPool(wifi.radio)
    requests = adafruit_requests.Session(pool, ssl.create_default_context())

    # Initialize Adafruit IO
    aio = adafruit_io.adafruit_io.IO_HTTP(AIO_USERNAME, AIO_KEY, requests)

    # print("Fetching time from Adafruit")
    # aio.receive_time()

    print("Fetch data")
    # progress_bar.set_progress(2)

    # Initialize board
    temp_sensor = adafruit_mcp9808.MCP9808(i2c)

    old_temp = fetch_temp_from_sleep()
    temp_in_f = temp_sensor.temperature * 1.8 + 32
    free_memory = gc.mem_free()
    battery = magtag.peripherals.battery

    print("Report the data")
    # progress_bar.set_progress(3)

    print("%0.3fF %dK %0.3fv" % (temp_in_f, free_memory / 1024, battery))
    try:
        # Create unique feeds for this device
        TEMP_FEED = "temperature" + "-" + CPU_ID
        VOLTAGE_FEED = "voltage" + "-" + CPU_ID
        aio.create_and_get_feed(TEMP_FEED)
        aio.create_and_get_feed(VOLTAGE_FEED)
        aio.send_data(TEMP_FEED, temp_in_f)
        aio.send_data(VOLTAGE_FEED, battery)
    except Exception as e:
        print(e)

    # progress_bar.set_progress(4)
    if abs(temp_in_f - old_temp) > 1:
        store_temp_in_sleep(temp_in_f)
        magtag.set_text("%dF %0.3fv" % (temp_in_f, battery))
    # progress_bar.clear()


def fetch_temp_from_sleep():
    # Pull old temperature from sleep_memory
    sleep_data = bytearray(4)
    sleep_data = alarm.sleep_memory[TEMP_POSITION:TEMP_WIDTH]
    return struct.unpack("f", sleep_data)[0]


def store_temp_in_sleep(value):
    sleep_data = struct.pack("f", value)
    alarm.sleep_memory[TEMP_POSITION:TEMP_WIDTH] = sleep_data


def scan_wifi_networks():
    print("Available WiFi networks:")
    for network in wifi.radio.start_scanning_networks():
        print(
            "\t%s\t\tRSSI: %d\tChannel: %d"
            % (str(network.ssid, "utf-8"), network.rssi, network.channel)
        )
    wifi.radio.stop_scanning_networks()


# def test_network():
#     TIME_URL = (
#         "https://io.adafruit.com/api/v2/%s/integrations/time/strftime?x-aio-key=%s&tz=%s"
#         % (AIO_USERNAME, AIO_KEY, TZ)
#     )
#     TIME_URL += "&fmt=%25Y-%25m-%25d+%25H%3A%25M%3A%25S.%25L+%25j+%25u+%25z+%25Z"
#     print("Fetching text from", TIME_URL)
#     response = requests.get(TIME_URL)
#     print("-" * 40)
#     print(response.text)
#     print("-" * 40)


def connect_to_wifi():
    # Initialize and test network
    print("My MAC addr:", [hex(i) for i in wifi.radio.mac_address])
    wifi_ssid = os.getenv("CIRCUITPY_WIFI_SSID")
    wifi_pass = os.getenv("CIRCUITPY_WIFI_PASSWORD")

    print("Connecting to %s" % wifi_ssid)
    wifi.radio.connect(wifi_ssid, wifi_pass)
    print("Connected to %s!" % wifi_ssid)
    print("My IP address is", wifi.radio.ipv4_address)
    watch.feed()


def temp_in_f():
    temp_sensor = adafruit_mcp9808.MCP9808(i2c)
    return temp_sensor.temperature * 1.8 + 32


class ProgressBar:
    def __init__(self, led_count, pixel_pin):
        self.led_count = led_count
        self.pixels = neopixel.NeoPixel(pixel_pin, led_count, brightness=0.2)

    def set_progress(self, progress):
        magtag.peripherals.neopixel_disable = False
        for i in range(self.led_count):
            if i < progress:
                self.pixels[i] = (0, 255, 0)  # Green
            else:
                self.pixels[i] = (255, 0, 0)  # Red
        self.pixels.show()

    def clear(self):
        self.pixels.fill((0, 0, 0))
        self.pixels.show()


# #####################################
# Start execution
# #####################################

# Initialize Watchdog
watch = microcontroller.watchdog
watch.timeout = 15
watch.mode = watchdog.WatchDogMode.RESET

# Initialize MagTag
magtag = MagTag()
magtag.add_text(
    text_position=(
        50,
        (magtag.graphics.display.height // 2) - 1,
    ),
    text_scale=3,
)

# Initialize board
i2c = board.I2C()

# Get Unique ID
CPU_ID = binascii.hexlify(microcontroller.cpu.uid).decode("ascii")

if not alarm.wake_alarm:
    do_first_time()

target_time = time.monotonic() + UPDATE_DELAY_TIME
try:
    do_every_time()
    watch.feed()

except Exception as e:
    print(e)

if time.monotonic() < target_time:
    delay = target_time - time.monotonic()
else:
    delay = 30

print("Sleep until next time: %d sec" % delay)
watch.deinit()
time_alarm = alarm.time.TimeAlarm(monotonic_time=time.monotonic() + delay)
alarm.exit_and_deep_sleep_until_alarms(time_alarm)

# #####################################
# Does not return. Exits, and restarts after timer.
# #####################################
