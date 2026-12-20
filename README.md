# msi-lightshow-ubuntu

Turn off the rainbow "light show" on an MSI GE66 Raider under Ubuntu: lightbar off, keyboard steady white. No MSI Center, no SteelSeries GG, no Windows.

> **Experimental.** These scripts write raw HID reports to the laptop's RGB controllers. They were written for one machine and have been verified only there. They are unofficial and not affiliated with MSI or SteelSeries. Use at your own risk, and no warranty is given.

## Demo

[Watch it on YouTube](https://youtu.be/0OmqFipTi98)

## Verified on

| | |
|---|---|
| Laptop | MSI GE66 Raider 10UE |
| OS | Ubuntu 26.04 LTS, kernel 7.0, Xorg or Wayland (the scripts talk to the hardware directly) |
| Lightbar | SteelSeries ALC, USB `1038:1132` |
| Keyboard | SteelSeries KLC, USB `1038:1122` |

Other MSI laptops with the same chips may work, but zone ids and mode bytes can differ. See [Finding your own device](#finding-your-own-device).

## Quick start

```bash
git clone https://github.com/MauricioMoldes/msi-lightshow-ubuntu.git
cd msi-lightshow-ubuntu
./msi-lights.sh
```

That turns the lightbar off and sets the keyboard to `b0ffb0`, which looks white on the tested keyboard. It asks for `sudo` itself, since `/dev/hidraw*` is root-only.

Requirements: Linux with hidraw, `python3` (standard library only), `sudo`.

## Files

| File | What it does |
|---|---|
| `msi-lights.sh` | POSIX shell wrapper: lightbar off, keyboard white, in one command |
| `msi-lightbar.py` | Lightbar controller |
| `msi-keyboard.py` | Keyboard backlight controller, all keys one colour |

### Wrapper

```bash
./msi-lights.sh                      # lightbar off, keyboard b0ffb0
KB_COLOR=ffffff ./msi-lights.sh      # another keyboard colour
BAR_COLOR=0000ff ./msi-lights.sh     # lightbar blue instead of off
```

### Lightbar

```bash
sudo python3 msi-lightbar.py --each --zones 0-63 --color 000000          # dry run
sudo python3 msi-lightbar.py --each --zones 0-63 --color 000000 --send   # off
sudo python3 msi-lightbar.py --each --zones 0-63 --color ff0000 --send   # red
```

Without `--send` it only prints what it would send.

### Keyboard

```bash
sudo python3 msi-keyboard.py                  # all keys ffffff (looks pinkish on the tested keyboard)
sudo python3 msi-keyboard.py --color b0ffb0   # white on the tested keyboard
sudo python3 msi-keyboard.py --color 000000   # all keys off
sudo python3 msi-keyboard.py --dry-run        # show it, send nothing
```

Typing is never affected: keypresses travel on a separate interface from the lighting controller.

## How it works

Each controller exposes two USB HID interfaces. One has a vendor-defined report descriptor containing a 524-byte feature report:

```
06 c0 ff 09 01 a1 01 06 c1 ff 15 00 26 ff 00 75 08
09 f0 95 40 81 02 09 f1 95 40 91 02 09 f2 96 0c 02 b1 02 c0
```

The scripts find that interface by scanning `/sys/class/hidraw`, then send a 524-byte report with the `HIDIOCSFEATURE` ioctl (Python is used because bash and awk cannot do ioctls):

```
byte 0     0x0c           opcode
byte 1     0x00
byte 2     mode           0x06 lightbar, 0x66 keyboard
byte 3     0x00
byte 4...  130 slots of 4 bytes: id, R, G, B     (id 0xff = unused)
```

The layout is borrowed from the Linux kernel patch adding RGB support for the MSI Raider A18 HX (a sibling chip), by David Glushkov. It turned out to fit the GE66 as well.

## What we found

- **One report per zone or key.** One big report with many zones only changed the first few (a ~5 cm section of the lightbar). Sending one id per report, in a loop, changes everything. That is what `--each` and `msi-keyboard.py` do.
- **The lightbar** responds to ids in `0-63`. A sweep of single zones shows the segments lighting one by one.
- **The keyboard** responds to key ids up to 254 (the keyboard script sweeps `0-254`).
- **Colour balance.** At `ffffff` the keyboard looks pink/violet, because the red and blue LEDs are brighter than the green. `b0ffb0` looks white. Tune `--color` for your unit.
- **The setting persists across a reboot** with no service needed.

## Not verified yet

- Behaviour after suspend/resume.
- Behaviour after a complete power-off.
- How to restore the factory light show. Since the state survives a reboot, a restart does not undo it. Windows with SteelSeries GG, or the BIOS, are the likely routes, but this is untested.

## Finding your own device

```bash
lsusb | grep -i steelseries
for d in /sys/class/hidraw/hidraw*; do
  echo "$d: $(grep -E 'HID_ID|HID_NAME' $d/device/uevent | tr '\n' ' ')"
done
od -An -tx1 -v /sys/class/hidraw/hidraw3/device/report_descriptor   # pick your node
```

If your controller has a different USB id, change `HID_ID` in the scripts. If nothing changes when you send a report, try another `--mode`.

## Credits

Payload layout from the Linux kernel `hid-steelseries` patch for the MSI Raider A18 HX by David Glushkov.
