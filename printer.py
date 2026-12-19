import common
import asyncio
import os
import json
import time
from flashforge import (
    ConnectOptions,
    PrinterConnectionError,
    PrinterDiscovery,
    connect_printer,
)

from flashforge.models.machine_info import Temperature
from dotenv import load_dotenv

load_dotenv()
printer_client = None
attributes_to_query = ["machine_state", "cooling_fan_speed", "print_bed", "extruder"]

async def get_target_printer(expected_serial):
    while True:
        common.log_event("Scanning network...")
        discovery = PrinterDiscovery()
        printers = await discovery.discover()

        if not printers:
            common.log_event("No printer clients found")
            common.log_event("Retrying in 20s")
            time.sleep(20)
            continue

        for p in printers:
            if p.serial_number == expected_serial:
                common.log_event(f"Printer found at {p.ip_address}")
                return p


async def initialize():
    global printer_client

    common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'CONNECTING'})}\n\n"

    check_code = os.getenv("FLASHFORGE_CHECK_CODE", "").strip()
    expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()

    if not expected_serial:
        common.log_event("Printer Serial not set")
        return 404
    elif not check_code:
        common.log_event("Printer Check Code not set")
        return 404

    target_printer = await get_target_printer(expected_serial)

    options = ConnectOptions(
        http_port=target_printer.event_port,
        tcp_port=target_printer.command_port, 
        check_code=check_code
    )

    # try:
    printer_client = await connect_printer(target_printer, options)
    # common.log_event(f"Connection established to {printer_client.capabilities.display_name}")
    # except PrinterConnectionError:
        # common.log_event("Incorrect Check Code")
        # print(check_code)
        # return 403


    await printer_client.init_control()
    common.log_event("Control session initialized")

    asyncio.create_task(printer_client.start_status_poller())
    return 200


async def start_status_poller():
    global printer_client

    while True:
        try:
            status = await printer_client.get_printer_status()
            
            if status is None:
                common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'DISCONNECTED'})}\n\n"
            else:
                data_dictionary = {}
                for attribute in attributes_to_query:
                    attribute_val = getattr(status, attribute)
                    
                    if isinstance(attribute_val, Temperature):
                        attribute_val_str = f"{round(attribute_val.current, 1)}/{round(attribute_val.set, 1)} °C"
                    else:
                        attribute_val_str = attribute_val.name if hasattr(attribute_val, 'name') else str(attribute_val)

                    data_dictionary[attribute.upper()] = attribute_val_str

                common.printer_stats = f"data: {json.dumps(data_dictionary)}\n\n"
                
        except Exception as e:
            common.log_event("ERROR: "+str(e))
            break
        
        await asyncio.sleep(2)

async def print_file_path(file_path):
    if not os.path.exists(file_path):
        common.log_event(f"File not Found: {file_path}")
        return

    await printer_client.control.home_axes()
    common.log_event("Axes homed successfully.")

    common.log_event(f"Uploading {file_path}...")
    await printer_client.job_control.upload_file_path(file_path, start_print=True, level_before_print=False)
    common.log_event("file_path upload complete.")