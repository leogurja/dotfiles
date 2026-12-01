#!/bin/bash
set -euo pipefail

# fixes a knockoff trackpad that reports itself as an Apple Magic Trackpad (05ac:0265)
# the kernel hands it to the magicmouse driver, which can't parse it, so nothing moves.
# it's really a Windows Precision Touchpad: this installs a udev rule that moves its
# touchpad interface (HID group 0004) to hid-multitouch. the genuine Apple one reports
# a vendor name, so it doesn't match "HID 05ac:0265" and is left alone.

RULE=/etc/udev/rules.d/99-fake-magic-trackpad.rules

sudo tee "$RULE" >/dev/null <<'EOF'
ACTION=="bind", SUBSYSTEM=="hid", DRIVER=="magicmouse", ENV{HID_ID}=="0003:000005AC:00000265", ENV{HID_NAME}=="HID 05ac:0265", ENV{MODALIAS}=="hid:b0003g0004*", RUN+="/bin/sh -c 'echo %k > /sys/bus/hid/drivers/magicmouse/unbind; echo %k > /sys/bus/hid/drivers/hid-multitouch/bind'"
EOF
sudo udevadm control --reload
echo "installed $RULE"

# fix it now if it's already plugged in, no replug needed
for dev in /sys/bus/hid/devices/*05AC:0265*; do
  [ -e "$dev" ] || continue
  grep -q '^MODALIAS=hid:b0003g0004' "$dev/uevent" || continue
  grep -q '^HID_NAME=HID 05ac:0265$' "$dev/uevent" || continue
  [ "$(basename "$(readlink -f "$dev/driver" 2>/dev/null)")" = magicmouse ] || continue
  id=$(basename "$dev")
  echo "$id" | sudo tee /sys/bus/hid/drivers/magicmouse/unbind >/dev/null
  echo "$id" | sudo tee /sys/bus/hid/drivers/hid-multitouch/bind >/dev/null
  echo "rebound $id to hid-multitouch"
done
