import printer
import asyncio
import os

def main():
    expected_serial = os.getenv("EXPECTED_SERIAL_NUMBER", "").strip()
    target_printer = asyncio.run(printer.get_target_printer(expected_serial))
    asyncio.run(printer.connect(target_printer))
    print("OK")

asyncio.run(main())
