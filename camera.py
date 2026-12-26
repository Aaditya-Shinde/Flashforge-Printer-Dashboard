import io
import time
from PIL import Image
from picamera2 import Picamera2
import cv2
import os
from pathlib import Path
import common
import shutil

picam2 = None
camera_backend = None
usb_cap = None


def _find_usb_camera_index(max_index=4):
    for index in range(max_index + 1):
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            ret, _ = cap.read()
            cap.release()
            if ret:
                return index
        cap.release()
    return None


def _init_usb_camera(index):
    global usb_cap, camera_backend
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        return False
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    usb_cap = cap
    camera_backend = "usb"
    common.log_event(f"USB Camera Initialized (index {index})")
    return True


def _init_csi_camera():
    global picam2, camera_backend
    try:
        common.log_event("Scanning for CSI Camera...")
        picam2 = Picamera2()
        common.log_event("CSI Camera Found")
        config = picam2.create_video_configuration(main={"size": (640, 480), "format": "BGR888"})
        picam2.configure(config)
        common.log_event("CSI Camera Configured")
        picam2.start()
        camera_backend = "csi"
        common.log_event("CSI Camera Initialized")
        return True
    except RuntimeError as e:
        if 'No camera number 0 found' in str(e):
            common.log_event("CSI Camera Not Found")
        else:
            common.log_event(f"Unknown CSI Camera Error: {e}...")
        picam2 = None
        return False


def initialize():
    global camera_backend

    common.log_event("Scanning for Camera...")
    usb_index = _find_usb_camera_index()
    if usb_index is not None and _init_usb_camera(usb_index):
        common.camera_found = True
        return

    if _init_csi_camera():
        common.camera_found = True
        return

    camera_backend = None
    common.log_event("Camera Not Found")
    common.camera_found = False


def stream_frames(stream_quality):
    while True:
        frame_bytes = capture_frame(frame_quality=stream_quality)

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
    if camera_backend == "usb":
        frame_array = _read_usb_frame_array()
    elif camera_backend == "csi":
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