import asyncio
import gc
import os
from pathlib import Path

from dotenv import load_dotenv
from flashforge import ConnectOptions, PrinterDiscovery, connect_printer
from flashforge.backends.connect import ConnectTarget
from flashforge.capabilities.models import PrinterModelId


async def run_discover():
    printers = await PrinterDiscovery().discover()
    return [
        (
            p.ip_address,
            p.serial_number,
            p.model,
            p.event_port,
            p.command_port,
        )
        for p in printers
    ]


async def run_connect(info, check_code: str, label: str):
    ip, serial, model, event_port, command_port = info
    target = ConnectTarget(
        ip_address=ip,
        serial_number=serial,
        model=PrinterModelId(str(model)) if model else PrinterModelId.ADVENTURER_5M,
        event_port=event_port,
        command_port=command_port,
    )
    backend = await connect_printer(target, ConnectOptions(check_code=check_code))
    try:
        print(f"[{label}] connected_backend:", type(backend).__name__)
    finally:
        await backend.dispose()


def main() -> None:
    load_dotenv(Path(".env"))
    check_code = os.environ["FLASHFORGE_CHECK_CODE"].strip()

    discovered = asyncio.run(run_discover())
    print("discovered:", discovered)

    # Test A: fresh event loop WITHOUT gc.collect()
    try:
        asyncio.run(run_connect(discovered[0], check_code, "no-gc"))
    except Exception as exc:
        print("[no-gc] FAILED:", type(exc).__name__, exc)

    # Test B: fresh event loop WITH gc.collect()
    gc.collect()
    asyncio.run(run_connect(discovered[0], check_code, "with-gc"))


if __name__ == "__main__":
    main()