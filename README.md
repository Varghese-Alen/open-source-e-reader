# Open source e-reader

A 7.8 inch e-paper reader you can print, build and repair. It has five real keys, a scroll dial and its own software. It reads PDF and EPUB, and works with Calibre.

**[Project page](https://varghese-alen.github.io/#/project/open-source-e-reader) · [Make your own](docs/diy-guide.md) · [Software](software) · [Download](https://github.com/Varghese-Alen/open-source-e-reader/archive/refs/heads/main.zip)**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/hero-dark.webp">
  <img src="media/hero-light.webp" alt="The reader in almond with a dark scroll dial, four dark keys and a plum power key">
</picture>

**Status: software runs, first build is next.** The case and the control board are designed and checked in software. Before you build, read [what to measure first](docs/measure-first.md).

## At a glance

| | |
|---|---|
| Screen | 7.8 inch e-paper, 1872 × 1404, 300 dots per inch, no touch, no light |
| Size | 136 × 215 × 14.2 mm |
| Weight | about 330 g, estimated |
| Controls | power, back, select, previous, next, and a scroll dial |
| Computer | Raspberry Pi Zero 2 W |
| Battery | 5000 mAh, about 20 hours of reading, calculated |
| Books | PDF and EPUB. Calibre converts the rest |
| Case | nine printed parts, PETG |

## Start here

| | |
|---|---|
| **[Make your own](docs/diy-guide.md)** | the DIY guide, eight steps from parts to a finished reader |
| **[Software](software)** | all code of the reader and the Calibre button |
| **[Notes on the software](docs/software.md)** | what it does, how it was made, what is tested |

## What you need

| List | What is in it |
|---|---|
| [Parts to buy](docs/components.md#1-parts-to-buy) | display, computer, battery, power board, small parts |
| [Parts to 3D print](docs/components.md#2-parts-to-3d-print) | nine parts, with weight and colour |
| [Custom board](docs/components.md#3-custom-board) | files for the board factory |
| [Print materials](docs/materials.md) | PETG, PLA, ASA, ABS and TPU compared |
| [DIY guide](docs/diy-guide.md) | testing, printing, wiring and assembly |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/exploded-dark.webp">
  <img src="media/exploded-light.webp" alt="Back plate, boards, middle plate, display, front, keys and dial pulled apart">
</picture>

## The cover stays when it is off

Press the power key and the cover of your book fills the screen. E-paper keeps a picture without power. After 15 quiet minutes the control board cuts the battery, and the cover is still there.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/sleep-dark.webp">
  <img src="media/sleep-light.webp" alt="The reader switched off, showing a book cover">
</picture>

## Its own software

The e-reader runs a program made only for it. It shows the books, listens to the keys and the dial, receives new books over Wi-Fi and keeps the cover on the screen when it is off. All of it is in the [`software`](software) folder. It was **vibe coded**. More in the [notes](docs/software.md).

### Try it now

It runs in a window on any computer with Python 3.11 or newer.

```
cd software
pip install pillow pypdfium2
python -m ereader --window "path/to/your/books"
```

You can point it at a folder of books or at your Calibre library. It only reads the library and never changes it.

<img src="media/screens.webp" alt="Eight screens: library, page, menu, contents, go to, send books, cover and a PDF page">

### Send books from Calibre

`software/e-reader-calibre-plugin.zip` adds the E-Reader button to Calibre. Mark some books, press it, and type the address and code shown on the reader. PDF and EPUB go as they are. Other formats become EPUB first.

## What is checked, and what is not

| Checked in software | Not checked yet |
|---|---|
| Parts fit together with no overlaps. The USB socket and the bought boards are simple blocks | A printed case |
| Control board: no errors in the circuit check, all connections routed | A made board |
| Reader: 16 automatic tests, and 4000 random key presses without a crash | Speed on the Raspberry Pi |
| Books sent from real Calibre 9.21 to the reader software | Real battery time |
| Display driver, against a simulated display board | The real display, and how its ribbon folds |

## Files

3D files are STEP and STL only, so any CAD program opens them. The native Creo files are not included.

## Licences

| Part | Licence |
|---|---|
| Case, control board, documents, pictures | [CERN-OHL-P-2.0](LICENSE.txt) |
| Reader software | [MIT](software/LICENSE.txt) |
| Calibre plugin | [GPL-3.0](software/calibre_plugin/LICENSE.txt) |
| Fonts | SIL Open Font License, texts next to the fonts |

Designed by [Alen Mammen Varghese](https://varghese-alen.github.io).

[Notices](NOTICE.md) · [How to help](CONTRIBUTING.md)
