import queue
import time

camera_found = False

last_frame_layer = 0
printer_stats = None

logs = []

def log_event(message):
    timestamp = time.strftime("%H:%M:%S")
    logs.append(f"[{timestamp}] {message}")

def keep_open():
    while True:
        time.sleep(100)