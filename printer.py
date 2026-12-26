import common
import camera
import asyncio
import os
import json
from flashforge import ConnectOptions, PrinterDiscovery, connect_printer

from dotenv import load_dotenv

load_dotenv()
printer_backend = None
attributes_to_query = {
    "machine_state": ["basic", "raw_status"], 
    "cooling_fan_speed": ["fan", "cooling_fan"], 
    "print_bed": ["temperature", "bed"], 
    "extruder": ["temperature", "extruder"]
    }

async def get_target_printer(expected_serial):
    while True:
        common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'SCANNING'})}\n\n"
        common.log_event("Scanning network...")
        discovery = PrinterDiscovery()
        printers = await discovery.discover()

        if not printers:
            common.log_event("No printer clients found")
            common.log_event("Retrying in 20s")
            await asyncio.sleep(20)
            continue

        for p in printers:
            if p.serial_number == expected_serial:
                common.log_event(f"Printer found at {p.ip_address}")
                return p

        common.log_event("No matching printer serial found")
        common.log_event("Retrying in 20s")
        await asyncio.sleep(20)

async def connect(target_printer):
    global printer_backend

    common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'CONNECTING'})}\n\n"

    check_code = os.getenv("FLASHFORGE_CHECK_CODE", "").strip()

    if not check_code:
        common.log_event("Printer Check Code not set")
        return


    options = ConnectOptions(
        http_port=target_printer.event_port,
        tcp_port=target_printer.command_port, 
        check_code=check_code
    )

    printer_backend = await connect_printer(target_printer, options)
    common.log_event(f"Connected to {printer_backend.identity.name}")
    try:
        await start_status_poller()
    finally:
        await printer_backend.dispose()


def get_stat(attribute_info, status):
    if attribute_info[0] == "temperature":
        raw_val = getattr(getattr(status, "temperatures"), attribute_info[1])
        display_val = f"{round(raw_val.current, 1)}/{round(raw_val.target, 1)} °C"

    elif attribute_info[0] == "fan":
        display_val = getattr(getattr(status, "fans"), attribute_info[1])
    elif attribute_info[0] == "basic":
        display_val = getattr(status, attribute_info[1]) 

    return str(display_val).upper()


async def start_status_poller():
    global printer_backend

    while True:
        try:
            status = await printer_backend.get_status()
            
            if status is None:
                common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'DISCONNECTED'})}\n\n"
                continue
            else:
                data_dictionary = {}

                for attribute_name in attributes_to_query:

                    data_dictionary[attribute_name.upper()] = get_stat(attributes_to_query[attribute_name], status)

                common.printer_stats = f"data: {json.dumps(data_dictionary)}\n\n"
            
            if hasattr(status, "job"):
                if getattr(getattr(getattr(status, "job"), "progress"), "current_layer") != common.last_frame_layer:
                    common.last_frame_layer += 1
                    asyncio.to_thread(camera.save_timelapse_frame(common.last_frame_layer))
                
        except Exception as e:
            common.log_event("ERROR: "+str(e))
            break
        
        await asyncio.sleep(0.25)

async def print_file_path(file_path):
    if not os.path.exists(file_path):
        common.log_event(f"File not Found: {file_path}")
        return

    await printer_backend.control.home_axes()
    common.log_event("Axes homed successfully.")

    common.log_event(f"Uploading {file_path}...")
    await printer_backend.job_control.upload_file_path(file_path, start_print=True, level_before_print=False)
    common.log_event("file_path upload complete.")