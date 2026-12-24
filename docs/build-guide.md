# Build and test guide

This is a prototype design. Go step by step and test each stage before the next one.

**Battery safety:** use a cell with a protection board, check plus and minus with a multimeter before you connect it, never bend, squeeze or pierce it, and do not leave the first charge alone. Disconnect the cell before you solder.

## 1. Try the software on your computer

You need Python 3.11 or newer.

```
cd software
pip install pillow pypdfium2
python -m er1 --window "path/to/your/books"
```

Arrow up and down turn the dial. Arrow left and right turn pages. Enter selects, Escape goes back, and P is the power key.

## 2. Test the display on the table

1. Write down the VCOM number printed on the ribbon, for example -1.50. Every panel has its own.
2. Connect the panel, its adapter and the display board as the maker shows. Set the board to SPI.
3. Put Raspberry Pi OS Lite (64-bit) on the card. Turn on Wi-Fi and SSH while you write it.
4. Wire the display to the Pi with the table below and power the Pi from its own USB socket.
5. Copy the `software` folder to the Pi and run:

```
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

## 3. Test the control board

Check with a multimeter that 3V3 and GND, and USB and GND, are not joined. Then wire it.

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

## 4. Put it together

1. Trim the plastic 40-pin socket off the display board. Do this slowly, pin by pin. Skip it if your case is thicker.
2. Screw the display board and the Pi to the middle plate. Tape down the cell, the power board and the adapter. Put polyimide tape under each board.
3. Press the bearing into the front from the inside. Glue the magnet into the dial, then push the dial shaft through the bearing.
4. Lay the front face down on a cloth. Put the glass in, then the middle plate.
5. Drop in the five keys, then lay the control board over them with its parts facing the front.
6. Hook the top edge of the back plate in, close it, and put in the seven screws. Stop when they are snug.

## 5. Check the finished reader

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

**Send books from Calibre:** open Menu, Send books on the reader. In Calibre choose Preferences, Plugins, Load plugin from file, and pick `ER-1-calibre-plugin.zip`. Mark books, press the ER-1 button and type the address and code from the screen. Any browser on the same Wi-Fi works too.

Books with copy protection cannot be opened.
