# Components

Everything you need, in four lists: parts to buy, parts to print, the custom board, and tools. Prices were seen on Indian shops on 25 December 2026. Stock changes fast, so check before you order.

## 1. Parts to buy

| Part | Exact type | Qty | Price seen | Notes |
|---|---|---|---|---|
| E-paper display | Waveshare 7.8 inch e-Paper HAT, 1872 × 1404, with IT8951 board | 1 | Rs 15,861.56 with tax ([Evelta](https://evelta.com/1872-1404-7-8inch-e-ink-display-hat-for-raspberry-pi/)) | The largest cost. The box also holds the adapter, ribbon and cables |
| Computer | Raspberry Pi Zero 2 W, without header | 1 | Rs 1,420 before tax ([Quartz](https://quartzcomponents.com/collections/raspberry-pi/products/raspberry-pi-zero-2-w)) | Not the older Zero W |
| Power board | Adafruit PowerBoost 1000C | 1 | about Rs 2,220 (Robu) | Charges the cell and makes 5 V. Often out of stock |
| Battery | Lithium polymer cell 605595, 3.7 V 5000 mAh, 6 × 55 × 95 mm, **with protection board** | 1 | not seen ([DNA Technology](https://www.dnatechindia.com/lipo-pack-605595-3-7v-5000mah-assembled-battery-buy-in-india.html)) | Measure the thickness: 6 mm is the limit |
| Memory card | microSD, 32 GB, from a known brand | 1 | | Holds the system and the books |
| Bearing | MR128ZZ, 8 × 12 × 3.5 mm | 1 | | For the scroll dial |
| Magnet | Round, 6 × 2.5 mm, **magnetised across the diameter** | 1 | | Often sold with AS5600 modules. A normal magnet does not work |
| Screws, case | M2.5 × 10 mm, countersunk, for plastic | 4 | | Back plate, control board, front |
| Screws, middle plate | M2.5 × 6 mm, countersunk, for plastic | 3 | | Back plate to middle plate |
| Screws, boards | M2.5 × 4 mm, pan head | 8 | | Display board and Raspberry Pi. Measure first |
| Wire | Silicone wire, 28 AWG for signals, 24 AWG for power | 1 m each | | |
| Tape | Thin double-sided foam tape, 0.5 mm, and polyimide tape | 1 each | | Cell, power board, adapter. Polyimide under the boards |

## 2. Parts to 3D print

Weights are calculated from the model.

| File | Part | Qty | Material | Colour | Weight |
|---|---|---|---|---|---|
| EREADER_P01_FRONT | Front | 1 | PETG | almond | 36 g |
| EREADER_P02_BACK | Back plate | 1 | PETG | carbon | 51 g |
| EREADER_P03_MIDDLE | Middle plate, holds the display and boards | 1 | PETG | any | 34 g |
| EREADER_P04_KEY_POWER | Power key | 1 | PETG | plum | under 1 g |
| EREADER_P04_KEY_BACK | Back key | 1 | PETG | carbon | under 1 g |
| EREADER_P04_KEY_SELECT | Select key | 1 | PETG | carbon | under 1 g |
| EREADER_P04_KEY_PREV | Previous page key | 1 | PETG | carbon | under 1 g |
| EREADER_P04_KEY_NEXT | Next page key | 1 | PETG | carbon | under 1 g |
| EREADER_P05_DIAL | Scroll dial | 1 | PETG | carbon | 2 g |

Settings and other materials are in [materials.md](materials.md).

## 3. Custom board

One board holds the keys, the dial sensor, the USB-C socket, the battery meter and the power switch. It has two layers, 127 × 29.7 mm, 1.6 mm thick, with all parts on one side.

| File | Use |
|---|---|
| `pcb/ereader_control_board_gerbers.zip` | Send this to a board factory |
| `pcb/bom.csv` | Parts on the board |
| `pcb/positions.csv` | For a factory that also places the parts |
| `pcb/schematic.pdf` | Circuit drawing |

| Parts on the board | Type | Qty |
|---|---|---|
| Dial sensor | AS5600-ASOM | 1 |
| Battery meter | MCP3221A5T-I/OT | 1 |
| Key switches | PTS645SM43SMTR92, 4.3 mm high | 5 |
| USB-C socket | HRO TYPE-C-31-M-12 | 1 |
| Transistors | BSS138 | 2 |
| Double diode | BAT54C | 1 |
| Resistors 0805 | 2 × 5.1k, 1 × 1k, 1 × 10k, 1 × 33k, 2 × 100k, 2 × 1M | 9 |
| Capacitors 0805 | 1 × 10 µF, 3 × 100 nF | 4 |

J2 and J3 stay empty. Solder the wires straight into the holes: a pin header is too tall for the case.

## 4. Software

| Software | Where it runs | Licence | Cost |
|---|---|---|---|
| E-reader, in `software/ereader` | On the reader | MIT | free |
| E-Reader button for Calibre, in `software/calibre_plugin` | In Calibre on your computer | GPL-3.0 | free |
| [Calibre](https://calibre-ebook.com) | On your computer | GPL-3.0 | free |
| Raspberry Pi OS Lite, 64-bit | On the reader | open source | free |

## 5. Tools

3D printer with a bed of at least 220 × 220 mm, soldering iron with a fine tip, caliper, multimeter, small screwdrivers, 2 mm drill or reamer, tweezers.
