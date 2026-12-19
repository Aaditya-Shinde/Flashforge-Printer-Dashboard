import common
import asyncio
import os
import json
from flashforge import FlashForgeClient, FiveMClientConnectionOptions, PrinterDiscovery
from flashforge.models.machine_info import Temperature
from dotenv import load_dotenv

async def initialize():
    global printer_client

    common.printer_stats = f"data: {json.dumps({'MACHINE_STATE': 'CONNECTING'})}\n\n"

    check_code = os.getenv("CHECK_CODE", "").strip()
    expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()

    print("Scanning network...")
    discovery = PrinterDiscovery()
    printers = await discovery.discover()

    if not printers:
        print("No printer clients found")
        return

    target_printer = printers[0]
    if expected_serial:
        for p in printers:
            print(p.serial_number)
            if p.serial_number == expected_serial:
                target_printer = p
                break

    print(f"Printer found at {target_printer.ip_address}")
    
    options = FiveMClientConnectionOptions(
        http_port=target_printer.event_port,
        tcp_port=target_printer.command_port,
    )

    async with FlashForgeClient(
        target_printer.ip_address,
        target_printer.serial_number,
        check_code,
        options=options,
    ) as client:
        print(f"Connection established to {client.printer_name}")

        await client.init_control()
        print("Control session initialized")
        printer_client = client

async def poll():
    global printer_client

    try:
        status = await printer_client.get_printer_status()
        print(status)
            
    except Exception as e:
        print("ERROR: "+str(e))

asyncio.run(initialize())
asyncio.run(poll())