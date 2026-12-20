#!/bin/sh
# msi-lights.sh - MSI GE66 Raider light setup in one command:
#   lightbar off, keyboard steady white (b0ffb0 looks white on this keyboard).
#
# Needs msi-lightbar.py and msi-keyboard.py in the same folder as this script.
#
#   ./msi-lights.sh                       apply (asks for sudo if needed)
#   KB_COLOR=ffffff ./msi-lights.sh       another keyboard colour
#   BAR_COLOR=0000ff ./msi-lights.sh      lightbar blue instead of off

set -eu

KB_COLOR=${KB_COLOR:-b0ffb0}
BAR_COLOR=${BAR_COLOR:-000000}
BAR_ZONES=${BAR_ZONES:-0-63}

DIR=$(cd "$(dirname "$0")" && pwd)

if [ "$(id -u)" -ne 0 ]; then
    exec sudo env "KB_COLOR=$KB_COLOR" "BAR_COLOR=$BAR_COLOR" \
        "BAR_ZONES=$BAR_ZONES" sh "$DIR/$(basename "$0")" "$@"
fi

for f in msi-lightbar.py msi-keyboard.py; do
    [ -f "$DIR/$f" ] || { echo "missing $DIR/$f" >&2; exit 1; }
done

echo "lightbar -> $BAR_COLOR"
python3 "$DIR/msi-lightbar.py" --each --zones "$BAR_ZONES" --color "$BAR_COLOR" --send

echo "keyboard -> $KB_COLOR"
python3 "$DIR/msi-keyboard.py" --color "$KB_COLOR"

echo "done"
