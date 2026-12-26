import queue
import time
import threading

camera_found = False
camera_state_version = 0
camera_lock = threading.Lock()

last_frame_layer = 0
printer_stats = None

logs = []

def log_event(message):
    timestamp = time.strftime("%H:%M:%S")
    logs.append(f"[{timestamp}] {message}")

def set_camera_found(found):
    global camera_found, camera_state_version
    with camera_lock:
        if camera_found != found:
            camera_found = found
            camera_state_version += 1

def keep_open():
    while True:
        time.sleep(100)