import common
import asyncio
import os
import json
import time
from flashforge import ConnectOptions, PrinterDiscovery, connect_printer

from flashforge.models.machine_info import Temperature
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
        print("Scanning network...")
        discovery = PrinterDiscovery()
        printers = await discovery.discover()

        if not printers:
            print("No printer clients found")
            print("Retrying in 20s")
            await asyncio.sleep(20)
            continue

        for p in printers:
            if p.serial_number == expected_serial:
                print(f"Printer found at {p.ip_address}")
                return p

        print("No matching printer serial found")
        print("Retrying in 20s")
        await asyncio.sleep(20)

async def connect(target_printer):
    global printer_backend

    common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'CONNECTING'})}\n\n"

    check_code = os.getenv("FLASHFORGE_CHECK_CODE", "").strip()

    if not check_code:
        print("Printer Check Code not set")
        return


    options = ConnectOptions(
        http_port=target_printer.event_port,
        tcp_port=target_printer.command_port, 
        check_code=check_code
    )

    printer_backend = await connect_printer(target_printer, options)
    print(f"Connected to {printer_backend.capabilities.display_name}")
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

    return display_val


async def start_status_poller():
    global printer_backend

    while True:
        try:
            status = await printer_backend.get_status()
            
            if status is None:
                common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'DISCONNECTED'})}\n\n"
            else:
                data_dictionary = {}

                for attribute_name in attributes_to_query:

                    data_dictionary[attribute_name.upper()] = get_stat(attributes_to_query[attribute_name], status)

                common.printer_stats = f"data: {json.dumps(data_dictionary)}\n\n"
            print(common.printer_stats)
                
        except Exception as e:
            print("ERROR: "+str(e))
            break
        
        await asyncio.sleep(10)

expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()
target_printer = asyncio.run(get_target_printer(expected_serial))
asyncio.run(connect(target_printer))
