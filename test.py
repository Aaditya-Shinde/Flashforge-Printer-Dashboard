import os
import re
from pathlib import Path

import camera


def get_starting_index(folder_name: str = "timelapse_frames") -> int:
    """Start after the highest existing frame-<n>.jpg index, or 0 if none exist."""
    folder = Path(folder_name)
    if not folder.exists():
        return 0

    max_idx = -1
    pattern = re.compile(r"^frame-(\d+)\.jpg$")
    for path in folder.iterdir():
        if path.is_file():
            match = pattern.match(path.name)
            if match:
                max_idx = max(max_idx, int(match.group(1)))
    return max_idx + 1


def main() -> None:
    camera.initialize()
    if getattr(camera, "picam2", None) is None:
        print("Camera could not be initialized. Exiting.")
        return

    frame_idx = get_starting_index()
    print("Camera ready.")
    print(f"Starting frame index: {frame_idx}")
    print("Controls: [0] Take snapshot | [1] Make timelapse and exit")

    try:
        while True:
            choice = input("\nEnter choice (0 or 1): ").strip()

            if choice == "0":
                camera.save_timelapse_frame(frame_idx)
                print(f"Saved timelapse_frames/frame-{frame_idx}.jpg")
                frame_idx += 1

            elif choice == "1":
                has_frames = os.path.isdir("timelapse_frames") and any(
                    f.endswith(".jpg") for f in os.listdir("timelapse_frames")
                )
                if has_frames:
                    print("Composing timelapse video (video.mp4)...")
                    camera.compose_timelapse()
                    print("Done.")
                else:
                    print("No .jpg frames found in timelapse_frames/; skipping composition.")
                break

            else:
                print("Invalid input. Enter 0 to take a snapshot or 1 to make timelapse and exit.")

    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        if getattr(camera, "picam2", None) is not None:
            try:
                camera.picam2.stop()
            except Exception:
                pass


if __name__ == "__main__":
    main()