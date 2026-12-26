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

def initialize():
    global picam2
    
    try:
        common.log_event("Scanning for Camera...")
        picam2 = Picamera2()
        common.log_event("Camera Found")
        config = picam2.create_video_configuration(main={"size": (640, 480), "format": "BGR888"})
        picam2.configure(config)
        common.log_event("Camera Configured")
        picam2.start()

        common.log_event("Camera Initialized")
        common.camera_found = True
    except RuntimeError as e:
        if 'No camera number 0 found' in str(e):
            common.log_event("Camera Not Found")
        else:
            common.log_event(f"Unkown Camera Error: {e}...")
        common.camera_found = False

def stream_frames(stream_quality):
    while True:
        frame_bytes = capture_frame(frame_quality=stream_quality)

        yield (b'--endofframe\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

        time.sleep(0.02)

def capture_frame(frame_quality):
    frame_array = picam2.capture_array("main")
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
