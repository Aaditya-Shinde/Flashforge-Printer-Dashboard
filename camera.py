import io
import time
from PIL import Image
from picamera2 import Picamera2
import cv2
import threading
import os
from pathlib import Path
import common
import shutil

picam2 = None
cam_backend_type = None
usb_cap = None
_last_reconnect_attempt = 0.0  
_last_usb_upgrade_check = 0.0
_camera_lock = threading.Lock()

def _release_backends():  
    global picam2, usb_cap, cam_backend_type  
    if usb_cap is not None:  
        try:  
            usb_cap.release()  
        except Exception:  
            pass  
        usb_cap = None  
    if picam2 is not None:  
        try:  
            picam2.stop()  
        except Exception:  
            pass  
        try:  
            picam2.close()  
        except Exception:  
            pass  
        picam2 = None  
    cam_backend_type = None  


def _find_usb_camera_index(max_index=4):
    for index in range(max_index + 1):
        cap = cv2.VideoCapture(index, cv2.CAP_V4L2)  
        if cap.isOpened():
            warmup_ok = True  
            for _ in range(4):  
                ret, _ = cap.read()  
                if not ret:  
                    warmup_ok = False  
                    break  
            cap.release()
            if warmup_ok:  
                return index
        cap.release()
    return None


def _init_usb_camera(index):
    global usb_cap, cam_backend_type
    cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
    if not cap.isOpened():
        return False
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    usb_cap = cap
    cam_backend_type = "usb"
    common.log_event(f"USB Camera Initialized (index {index})")
    return True


def _init_csi_camera():
    global picam2, cam_backend_type
    try:
        common.log_event("Scanning for CSI Camera...")
        picam2 = Picamera2()
        common.log_event("CSI Camera Found")
        config = picam2.create_video_configuration(main={"size": (640, 480), "format": "BGR888"})
        picam2.configure(config)
        picam2.start()
        cam_backend_type = "csi"
        common.log_event("CSI Camera Initialized")
        return True
    except RuntimeError as e:
        if 'No camera number 0 found' in str(e):
            common.log_event("CSI Camera Not Found")
        else:
            common.log_event(f"Unknown CSI Camera Error: {e}...")
        _release_backends()
        return False


def initialize():
    global cam_backend_type

    _release_backends()
    common.log_event("Scanning for Camera...")
    usb_index = _find_usb_camera_index()
    if usb_index is not None and _init_usb_camera(usb_index):
        common.camera_found = True
        return

    if _init_csi_camera():
        common.camera_found = True
        return

    cam_backend_type = None
    common.log_event("Camera Not Found")
    common.camera_found = False


def _handle_disconnect(error):
    global _last_reconnect_attempt
    was_found = common.camera_found
    _release_backends()
    common.camera_found = False
    _last_reconnect_attempt = time.monotonic() 
    if was_found:
        common.log_event(f"Camera disconnected ({error}); pausing stream")


def _try_reconnect(cooldown_s=2.0):
    global _last_reconnect_attempt
    now = time.monotonic()
    if now - _last_reconnect_attempt < cooldown_s:
        return False
    _last_reconnect_attempt = now

    if cam_backend_type == "csi" and common.camera_found:
        usb_index = _find_usb_camera_index()
        if usb_index is not None:
            _release_backends()
            if _init_usb_camera(usb_index):
                common.camera_found = True
                common.log_event("Switched from CSI to USB camera")
                return True
            initialize()
            return common.camera_found
        return True

    initialize()
    if common.camera_found:
        common.log_event("Camera reconnected; resuming stream")
        return True
    return False

def _try_upgrade_to_usb(cooldown_s=2.0):
    global _last_usb_upgrade_check
    if cam_backend_type != "csi" or not common.camera_found:
        return False
    now = time.monotonic()
    if now - _last_usb_upgrade_check < cooldown_s:
        return False
    _last_usb_upgrade_check = now

    usb_index = _find_usb_camera_index()
    if usb_index is None:
        return False

    _release_backends()
    if _init_usb_camera(usb_index):
        common.camera_found = True
        common.log_event(f"Switched from CSI to USB camera (index {usb_index})")
        return True

    initialize()
    return common.camera_found


def stream_frames(stream_quality):
    while True:
        try:
            if not common.camera_found or cam_backend_type is None:
                _try_reconnect()
                time.sleep(0.5)
                continue
            # _try_upgrade_to_usb()
            frame_bytes = capture_frame(frame_quality=stream_quality)
        except Exception as e:
            _handle_disconnect(e)
            time.sleep(0.5)
            continue

        yield (b'--endofframe\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

        time.sleep(0.02)


def _read_usb_frame_array():
    if usb_cap is None or not usb_cap.isOpened():
        raise RuntimeError("USB camera not initialized")
    ret, frame_array = usb_cap.read()
    if not ret or frame_array is None:
        raise RuntimeError("Failed to read frame from USB camera")
    return cv2.cvtColor(frame_array, cv2.COLOR_BGR2RGB)


def _read_csi_frame_array():
    if picam2 is None:
        raise RuntimeError("CSI camera not initialized")
    return picam2.capture_array("main")


def capture_frame(frame_quality):
    with _camera_lock:
        if cam_backend_type == "usb":
            frame_array = _read_usb_frame_array()
        elif cam_backend_type == "csi":
            frame_array = _read_csi_frame_array()
        else:
            raise RuntimeError("No camera backend initialized")
        img = Image.fromarray(frame_array)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=frame_quality)
        frame_bytes = buffer.getvalue()
        return frame_bytes


def save_timelapse_frame(index):
    frame_bytes = capture_frame(90)

    folder = Path("timelapse_frames")
    folder.mkdir(parents=True, exist_ok=True)

    filename = f"frame-{index}.jpg"

    file_path = folder/filename
    file_path.write_bytes(frame_bytes)


def compose_timelapse(frame_rate):
    image_folder = "timelapse_frames"
    video_name = "timelapse.mp4"

    images = [
        img for img in os.listdir(image_folder) if img.endswith(".jpg")
    ]
    images.sort(key=lambda x: int(x.split("-")[1].split(".")[0]))

    frame = cv2.imread(os.path.join(image_folder, images[0]))
    height, width, layers = frame.shape

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    video = cv2.VideoWriter(video_name, fourcc, frame_rate, (width, height))

    for image in images:
        video.write(cv2.imread(os.path.join(image_folder, image)))

    cv2.destroyAllWindows()
    video.release()

    shutil.rmtree(image_folder)