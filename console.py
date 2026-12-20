#!/usr/bin/env python3
"""Receive-only monitor for the lab kernel's USB gadget console."""
import argparse
import os
import time
import usb.core
import usb.util

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--seconds", type=int, default=108)
args = parser.parse_args()
if not 1 <= args.seconds <= 3660:
    parser.error("capture duration must be between 1 and 3660 seconds")
deadline = time.monotonic()+55
while time.monotonic()<deadline:
    dev = usb.core.find(idVendor=0x18d1,idProduct=0x4ee7)
    if dev:
        try:
            if dev.serial_number == os.environ["MUNCH_SERIAL"] and dev.product == 'Android 17 trial console':
                interface = dev.get_active_configuration()[(0,0)]
                if (interface.bInterfaceClass,interface.bInterfaceSubClass,interface.bInterfaceProtocol)==(255,0,0):
                    break
        except usb.core.USBError:
            pass
    time.sleep(.1)
else:
    raise SystemExit("No munch console enumerated")
print("USB_CONSOLE_ATTACHED", flush=True)
endpoint = next(ep for ep in interface if usb.util.endpoint_direction(ep.bEndpointAddress)==usb.util.ENDPOINT_IN)
deadline = time.monotonic()+args.seconds
while time.monotonic()<deadline:
    try:
        buf = endpoint.read(512,timeout=1000)
    except usb.core.USBTimeoutError:
        continue
    except usb.core.USBError as exc:
        print("USB disconnected",exc)
        break
    print(bytes(buf).decode("utf-8","replace"),end="",flush=True)
