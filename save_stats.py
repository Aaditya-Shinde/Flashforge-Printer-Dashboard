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
        await take_snapshot()
    finally:
        await printer_backend.dispose()


async def take_snapshot():
    global printer_backend

    print("Taking snapshot...")
    status = await printer_backend.get_status()
            
    print("Saving Snapshot...")
    with open("sample_status.txt", "w") as file:
        file.write(str(status))
    print("Snapshot Saved")

expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()
target_printer = asyncio.run(get_target_printer(expected_serial))
asyncio.run(connect(target_printer))
