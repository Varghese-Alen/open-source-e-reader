# Make your own e-reader

A step-by-step guide, from an empty table to a finished reader. The case and board are a prototype design that nobody has built yet, so test each step before you start the next.

**You should be able to:** use a 3D printer and solder small wires. The board parts are small, so you can let the board factory place them.

**Battery safety:** use a cell with a protection board, check plus and minus with a multimeter before you connect it, never bend, squeeze or pierce it, and do not leave the first charge alone. Disconnect the cell before you solder.

## The plan

| Step | What you do | You need |
|---|---|---|
| 1 | Try the software on your computer | a computer |
| 2 | Buy the display and computer, test them on the table | [parts to buy](components.md#1-parts-to-buy) |
| 3 | Measure the parts and print a fit test | caliper, a little PLA |
| 4 | Order and test the control board | [board files](../pcb) |
| 5 | Print the final parts | about 150 g of PETG |
| 6 | Wire it | soldering iron |
| 7 | Put it together | small screwdriver |
| 8 | Check it, then read | a book |

All software links are in [links.md](links.md).

## 1. Try the software on your computer

Install [Python](https://www.python.org/downloads/) 3.11 or newer. Download this project with the green Code button on GitHub, then Download ZIP, and unpack it. Open a terminal in the unpacked folder.

```
cd software
pip install pillow pypdfium2
python -m ereader --window "path/to/your/books"
```

Arrow up and down turn the dial. Arrow left and right turn pages. Enter selects, Escape goes back, and P is the power key.

## 2. Test the display on the table

1. Write down the VCOM number printed on the ribbon, for example -1.50. Every panel has its own.
2. Connect the panel, its adapter and the display board as the maker shows. Set the board to SPI.
3. Put Raspberry Pi OS Lite (64-bit) on the card with [Raspberry Pi Imager](https://www.raspberrypi.com/software/). In its settings, name the computer `ereader`, and set your user name, your Wi-Fi and SSH.
4. Wire the display to the Pi with the table below and power the Pi from its own USB socket.
5. Copy the `software` folder to the Pi, connect to it and run the setup. Use your own user name:

```
scp -r software yourname@ereader.local:
ssh yourname@ereader.local
cd software/setup
sh setup.sh -1.50
sudo reboot
```

Use your own number. The library should appear. The buttons do nothing yet.

| Display board | Raspberry Pi pin |
|---|---|
| 5V | 2 |
| GND | 6 |
| MISO | 21 (GPIO 9) |
| MOSI | 19 (GPIO 10) |
| SCK | 23 (GPIO 11) |
| CS | 24 (GPIO 8) |
| RST | 11 (GPIO 17) |
| HRDY | 18 (GPIO 24) |

## 3. Measure, then print a fit test

1. Go through [measure-first.md](measure-first.md) with a caliper.
2. Print the middle plate, the dial and one key in PLA.
3. Fold the display ribbon behind the plate once, in a wide curve. If it does not reach, stop here and change the plate.
4. Push the bearing on the dial shaft. It should turn freely.

## 4. Order and test the control board

1. Upload `pcb/ereader_control_board_gerbers.zip` to a board factory. Choose 2 layers and 1.6 mm. Everything else can stay on the usual setting.
2. To have the parts placed as well, also upload `pcb/bom.csv` and `pcb/positions.csv`, for the top side. Compare the factory's preview with the picture of the board before you pay.
3. If you solder it yourself, start with the USB-C socket and the dial sensor, then the small parts, then the five keys.
4. Leave J2 and J3 empty. They are only holes for wires.

Check with a multimeter that 3V3 and GND, and USB and GND, are not joined. Do not connect the battery yet.

## 5. Print the final parts

Print everything in PETG. Settings for each part are in [materials.md](materials.md). Clean the two bearing surfaces and the screw holes, and check that every key slides freely.

## 6. Wire it

Cut the wires a little longer than the way they have to go. Lay them flat beside the boards, not over the battery.

| Control board J3 | Raspberry Pi pin |
|---|---|
| 3V3 | 1 |
| GND | 9 |
| SDA | 3 (GPIO 2) |
| SCL | 5 (GPIO 3) |
| HOLD | 7 (GPIO 4) |
| PWR | 37 (GPIO 26) |
| BACK | 29 (GPIO 5) |
| SEL | 31 (GPIO 6) |
| PREV | 33 (GPIO 13) |
| NEXT | 35 (GPIO 19) |

| Control board J2 | Power board |
|---|---|
| USB | USB |
| BAT | Bat |
| EN | EN |
| GND | GND |

The power board output goes to the Pi: 5V to pin 4, GND to pin 14.

Test in this order: keys, dial with the magnet held about 1 mm above the sensor, charging, then the battery. With the battery alone, one press of the power key should start the reader. After it switches off, measure the 5 V output: it should fall to zero.

## 7. Put it together

1. Trim the plastic 40-pin socket off the display board. Do this slowly, pin by pin. Skip it if your case is thicker.
2. Screw the display board and the Pi to the middle plate. Tape down the cell, the power board and the adapter. Put polyimide tape under each board.
3. Press the bearing into the front from the inside. Glue the magnet into the dial, then push the dial shaft through the bearing.
4. Lay the front face down on a cloth. Put the glass in, then the middle plate.
5. Drop in the five keys, then lay the control board over them with its parts facing the front.
6. Hook the top edge of the back plate in, close it, and put in the seven screws. Stop when they are snug.

## 8. Check the finished reader

- Every key clicks and comes back.
- One turn of the dial moves 24 steps, and no step comes by itself.
- Press the power key: the cover of your book appears. Press again: you are back on the same page.
- Leave it alone. After 10 minutes the cover appears. After 15 minutes it switches off and the cover stays.
- Charge it once while you watch. Nothing should get hot.

## Using it

| Control | In a book | In a list |
|---|---|---|
| Dial | turn pages | move up and down |
| Previous, next | turn pages | jump a page |
| Select | menu: contents, bookmarks, text size, PDF view | open |
| Back | library | go back. In the library: menu |
| Power | show the cover | show the cover |

**Send books from Calibre:** open Menu, Send books on the reader. In Calibre choose Preferences, Plugins, Load plugin from file, and pick `e-reader-calibre-plugin.zip`. Mark books, press the E-Reader button and type the address and code from the screen. Any browser on the same Wi-Fi works too.

Books with copy protection cannot be opened.

## If something does not work

| What you see | Try this |
|---|---|
| The screen stays empty | Check that the display board is set to SPI, and check the eight wires. Look at the message with `journalctl -u ereader -b` |
| "the display board does not answer" | Check HRDY, RST and CS, then the ribbon in its adapter |
| Pale or dirty picture | Check the VCOM number in `~/.ereader/config.json` |
| The dial does nothing | The magnet must be magnetised across, and sit about 1 mm above the sensor. `i2cdetect -y 1` should show 36 (from the i2c-tools package) |
| The dial turns the wrong way | In `controls.py`, swap the words `"down"` and `"up"` in `watch` |
| It switches off after about ten seconds | The HOLD wire to pin 7 is loose, or the setup was not run |
| Calibre cannot find the reader | Open Send books on the reader and type the address shown there. Both must be on the same Wi-Fi |
