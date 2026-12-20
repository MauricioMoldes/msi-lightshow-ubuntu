#!/usr/bin/env python3
"""msi-lightbar.py - EXPERIMENTAL lightbar control for the MSI GE66 Raider
(SteelSeries ALC, USB 1038:1132) on Linux.

The payload layout is borrowed from the kernel's MSI Raider A18 HX ALC support
(a different chip, 1038:1161). It is a best guess for 1038:1132, but it has
been confirmed to work on a GE66 Raider 10UE.

  Dry run (default, sends nothing):
      sudo python3 msi-lightbar.py --each --zones 0-63 --color 000000
  Turn the bar off (one report per zone, which is what the controller needs):
      sudo python3 msi-lightbar.py --each --zones 0-63 --color 000000 --send
  Set a colour to test:
      sudo python3 msi-lightbar.py --each --zones 0-63 --color ff0000 --send

Without --each, all zones go in a single report, and this controller seems to
apply only the first few of them.
Python is used because setting a HID feature report needs an ioctl, which
bash and awk cannot do.
"""
import argparse
import fcntl
import glob
import os
import sys
import time

HID_ID = "HID_ID=0003:00001038:00001132"
# Report descriptor fragment: Report Count 0x020C (524), Feature (Data,Var,Abs)
FEATURE_524 = b"\x96\x0c\x02\xb1\x02"
REPORT_LEN = 524
OPCODE = 0x0C
SLOTS = (REPORT_LEN - 4) // 4  # 130 slots of: zone id, R, G, B


def hidiocsfeature(length):
    # _IOC(_IOC_WRITE | _IOC_READ, 'H', 0x06, length)
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06


def find_device():
    """Return /dev/hidrawN for the ALC interface that has the 524-byte
    feature report."""
    for d in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(d + "/device/uevent") as f:
                if HID_ID not in f.read():
                    continue
            with open(d + "/device/report_descriptor", "rb") as f:
                if FEATURE_524 not in f.read():
                    continue
        except OSError:
            continue
        return "/dev/" + os.path.basename(d)
    return None


def parse_zones(text):
    zones = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            zones.extend(range(int(lo, 0), int(hi, 0) + 1))
        else:
            zones.append(int(part, 0))
    for z in zones:
        if not 0 <= z < 0xFF:
            sys.exit("zone ids must be 0..254 (0xff means 'unused'): %d" % z)
    return zones


def build_payload(mode, zones, r, g, b):
    if len(zones) > SLOTS:
        sys.exit("too many zones for one report, the report only has %d slots" % SLOTS)
    buf = bytearray(REPORT_LEN)
    buf[0] = OPCODE
    buf[1] = 0x00
    buf[2] = mode
    buf[3] = 0x00
    for i in range(SLOTS):          # mark every slot unused first
        buf[4 + i * 4] = 0xFF
    for i, z in enumerate(zones):   # then fill the requested zones
        buf[4 + i * 4] = z
        buf[5 + i * 4] = r
        buf[6 + i * 4] = g
        buf[7 + i * 4] = b
    return bytes(buf)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--color", default="000000", help="RRGGBB hex, default 000000 (off)")
    p.add_argument("--zones", default="0-63", help="zone ids, e.g. 0-63 or 0,1,2,5")
    p.add_argument("--each", action="store_true",
                   help="send one report per zone (needed on the GE66)")
    p.add_argument("--delay", type=float, default=0.05,
                   help="seconds between reports with --each, default 0.05")
    p.add_argument("--mode", default="6", help="mode byte, default 6")
    p.add_argument("--device", help="hidraw node, auto-detected by default")
    p.add_argument("--send", action="store_true", help="actually send it")
    a = p.parse_args()

    if len(a.color) != 6:
        sys.exit("--color must be 6 hex digits, e.g. ff0000")
    r, g, b = (int(a.color[i:i + 2], 16) for i in (0, 2, 4))
    mode = int(a.mode, 0)
    zones = parse_zones(a.zones)
    if a.each:
        payloads = [build_payload(mode, [z], r, g, b) for z in zones]
    else:
        payloads = [build_payload(mode, zones, r, g, b)]

    dev = a.device or find_device()
    if not dev:
        sys.exit("could not find the ALC (1038:1132) hidraw node with a 524-byte feature report")

    print("device : %s" % dev)
    print("mode   : 0x%02x   colour: %02x%02x%02x   zones: %s   reports: %d"
          % (mode, r, g, b, a.zones, len(payloads)))
    print("payload: %s ..." % " ".join("%02x" % x for x in payloads[0][:36]))

    if not a.send:
        print("dry run, nothing sent (add --send to send it)")
        return

    try:
        fd = os.open(dev, os.O_RDWR)
    except PermissionError:
        sys.exit("permission denied, run with sudo")
    try:
        for payload in payloads:
            # hidraw wants the report id (0 = unnumbered) as the first byte
            buf = bytearray(b"\x00" + payload)
            fcntl.ioctl(fd, hidiocsfeature(len(buf)), buf)
            if a.each:
                time.sleep(a.delay)
    finally:
        os.close(fd)
    print("sent %d report(s)." % len(payloads))


if __name__ == "__main__":
    main()
