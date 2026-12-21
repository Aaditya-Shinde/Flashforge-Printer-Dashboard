import common
import web_ui
import camera
import printer

import json
import threading
import asyncio
import os

def main():
    flask_thread = threading.Thread(target=web_ui.start_app, daemon=True)
    flask_thread.start()

    camera.initialize()

    expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()
    target_printer = asyncio.run(printer.get_target_printer(expected_serial))
    asyncio.run(printer.connect(target_printer))
    asyncio.create_task(printer_client.start_status_poller())

    common.keep_open()


if __name__ == "__main__":
    main()