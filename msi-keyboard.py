#!/usr/bin/env python3
"""msi-keyboard.py - EXPERIMENTAL keyboard backlight control for the MSI GE66
Raider (SteelSeries KLC, USB 1038:1122) on Linux.

Sets every key to one colour, white by default, and stops the rainbow.
The payload layout is borrowed from the kernel's MSI Raider A18 HX support
(a sibling chip) and is untested on the GE66 keyboard.

  sudo python3 msi-keyboard.py                  all keys white
  sudo python3 msi-keyboard.py --color ff8000   all keys orange
  sudo python3 msi-keyboard.py --color 000000   all keys off
  sudo python3 msi-keyboard.py --dry-run        show what would be sent

It sends one report per key id, because this kind of controller only applies
the first few entries of a big report. Python is used because setting a HID
feature report needs an ioctl, which bash and awk cannot do.
"""
import argparse
import fcntl
import glob
import os
import sys
import time

HID_ID = "HID_ID=0003:00001038:00001122"
# Report descriptor fragment: Report Count 0x020C (524), Feature (Data,Var,Abs)
FEATURE_524 = b"\x96\x0c\x02\xb1\x02"
REPORT_LEN = 524
OPCODE = 0x0C
SLOTS = (REPORT_LEN - 4) // 4  # 130 slots of: key id, R, G, B


def hidiocsfeature(length):
    # _IOC(_IOC_WRITE | _IOC_READ, 'H', 0x06, length)
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06


def find_device():
    """Return /dev/hidrawN for the KLC interface that has the 524-byte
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


def parse_ids(text):
    ids = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            ids.extend(range(int(lo, 0), int(hi, 0) + 1))
        else:
            ids.append(int(part, 0))
    for i in ids:
        if not 0 <= i < 0xFF:
            sys.exit("ids must be 0..254 (0xff means 'unused'): %d" % i)
    return ids


def build_payload(mode, key_id, r, g, b):
    buf = bytearray(REPORT_LEN)
    buf[0] = OPCODE
    buf[1] = 0x00
    buf[2] = mode
    buf[3] = 0x00
    for i in range(SLOTS):          # mark every slot unused first
        buf[4 + i * 4] = 0xFF
    buf[4] = key_id                 # then fill the single key
    buf[5] = r
    buf[6] = g
    buf[7] = b
    return bytes(buf)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--color", default="ffffff", help="RRGGBB hex, default ffffff (white)")
    p.add_argument("--keys", default="0-254", help="key ids, e.g. 0-254 or 1,2,3")
    p.add_argument("--delay", type=float, default=0.02,
                   help="seconds between reports, default 0.02")
    p.add_argument("--mode", default="0x66", help="mode byte, default 0x66")
    p.add_argument("--device", help="hidraw node, auto-detected by default")
    p.add_argument("--dry-run", action="store_true", help="show it, send nothing")
    a = p.parse_args()

    if len(a.color) != 6:
        sys.exit("--color must be 6 hex digits, e.g. ffffff")
    r, g, b = (int(a.color[i:i + 2], 16) for i in (0, 2, 4))
    mode = int(a.mode, 0)
    ids = parse_ids(a.keys)
    payloads = [build_payload(mode, k, r, g, b) for k in ids]

    dev = a.device or find_device()
    if not dev:
        sys.exit("could not find the keyboard (1038:1122) hidraw node with a "
                 "524-byte feature report")

    print("device : %s" % dev)
    print("mode   : 0x%02x   colour: %02x%02x%02x   keys: %s   reports: %d"
          % (mode, r, g, b, a.keys, len(payloads)))
    print("payload: %s ..." % " ".join("%02x" % x for x in payloads[0][:36]))

    if a.dry_run:
        print("dry run, nothing sent")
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
            time.sleep(a.delay)
    finally:
        os.close(fd)
    print("sent %d report(s)." % len(payloads))


if __name__ == "__main__":
    main()
