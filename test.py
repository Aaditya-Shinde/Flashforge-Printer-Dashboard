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
async def get_target_printer(expected_serial):
    print("Scanning network...")
    discovery = PrinterDiscovery()
    printers = await discovery.discover()

    for p in printers:
        if p.serial_number == expected_serial:
            print(f"Printer found at {p.ip_address}")
            return p


async def initialize():
    global printer_client

    check_code = os.getenv("FLASHFORGE_CHECK_CODE", "").strip()
    expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()

    if not expected_serial:
        print("Printer Serial not set")
        return 404
    elif not check_code:
        print("Printer Check Code not set")
        return 404

    target_printer = await get_target_printer(expected_serial)

    options = ConnectOptions(
        check_code=check_code
    )

    # try:
    printer_client = await connect_printer(target_printer, options)


    await printer_client.init_control()
    print("Control session initialized")

    asyncio.create_task(printer_client.start_status_poller())
    return 200

# asyncio.run(initialize())


async def connect_first_printer():
    """Discovers printers and connects to the first one."""
    printers = await PrinterDiscovery().discover()
    if not printers:
        print("No printers found")
        return None
    check_code = os.getenv("FLASHFORGE_CHECK_CODE", "").strip() or None
    try:
        return await connect_printer(printers[0], ConnectOptions(check_code=check_code))
    except PrinterConnectionError as error:
        print(f"Could not connect: {error}")
        return None

asyncio.run(connect_first_printer())