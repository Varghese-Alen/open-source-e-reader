#!/bin/sh
# Sets up the reader on Raspberry Pi OS Lite (64-bit).  Run on the Pi, in this folder:  sh setup.sh -1.50
# The number is the VCOM value printed on the ribbon cable of your panel.
set -eu
[ "$(id -u)" -ne 0 ] || { echo "Run this as your normal user, not with sudo."; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo "Use the 64-bit Raspberry Pi OS Lite."; exit 1; }
VCOM="${1:-}"
echo "$VCOM" | grep -Eq '^-[0-3]\.[0-9]{1,2}$' || { echo "Give the VCOM value from the ribbon cable, for example: sh setup.sh -1.50"; exit 1; }
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ME="$(id -un)"

sudo apt-get update
sudo apt-get install -y python3-venv python3-numpy python3-pil python3-spidev python3-smbus2 python3-gpiozero python3-lgpio

mkdir -p "$HOME/er1" "$HOME/.er1" "$HOME/Books"
cp -r "$HERE/er1" "$HOME/er1/"
python3 -m venv --system-site-packages "$HOME/er1/venv"
"$HOME/er1/venv/bin/pip" install pypdfium2
[ -f "$HOME/.er1/config.json" ] || printf '{"folders": ["~/Books"], "vcom": %s}\n' "$VCOM" > "$HOME/.er1/config.json"

# buses for the display and the control board; pin 4 keeps the battery connected until the system has stopped
CONF=/boot/firmware/config.txt
if ! grep -q "^# ER-1 reader" "$CONF"; then
    sudo cp "$CONF" "$CONF.before-er1"
    sudo tee -a "$CONF" > /dev/null <<EOF

[all]
# ER-1 reader
gpio=4=op,dh
dtoverlay=gpio-poweroff,gpiopin=4,active_low=1
dtparam=spi=on
dtoverlay=spi0-0cs
dtparam=i2c_arm=on
EOF
fi
echo i2c-dev | sudo tee /etc/modules-load.d/er1.conf > /dev/null

sed -e "s|@USER@|$ME|" -e "s|@HOME@|$HOME|g" "$HERE/setup/er1.service" | sudo tee /etc/systemd/system/er1.service > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable er1.service
echo "Done. Copy books to $HOME/Books, then restart:  sudo reboot"
