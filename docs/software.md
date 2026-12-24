# Notes on the reader software

This e-reader has its own software, made only for it. All of it is public, in the [`software`](../software) folder.

**It was vibe coded.** I described what I wanted in plain words and let the code be written from that, instead of typing it line by line. Automatic tests check it, but nobody has reviewed every line. Read it before you rely on it.

## What I asked for

- the look of a Swiss book: one grid, few lines, the same fonts as my website
- no touch: everything works with five keys and a scroll dial
- the cover of the book stays on the screen when the reader is off
- my own PDFs and books, straight from Calibre

## The pieces

| Folder | What it is | Runs on | Licence |
|---|---|---|---|
| [`software/ereader`](../software/ereader) | The reader itself | the e-reader, or a window on your computer | MIT |
| [`software/calibre_plugin`](../software/calibre_plugin) | The Send to E-Reader button | Calibre | GPL-3.0 |
| [`software/setup`](../software/setup) | Installs the reader on the Raspberry Pi | the e-reader | MIT |
| [`software/tests`](../software/tests) | 16 automatic tests, and the script that draws the screenshots | your computer | MIT |

| File in `software/ereader` | Job |
|---|---|
| `app.py` | every screen and what each key does |
| `type.py` | grid, fonts and line breaking |
| `pdf.py` | shows PDFs, cuts white margins, zooms, sets contrast |
| `epub.py` | sets EPUB text line by line |
| `library.py` | finds books, reads a Calibre library, remembers your place |
| `receiver.py` | takes books over Wi-Fi, only while the Send books page is open and only with the code on the screen |
| `panel.py` | drives the e-paper display |
| `controls.py` | keys, dial, battery and power |
| `window.py` | shows the reader on a computer |

## What it can do

- PDF: margins cut away, three views, contrast, contents, bookmarks, go to a page
- EPUB: five text sizes, contents, bookmarks, pictures
- Cover on the screen after 10 quiet minutes, full power off after 15
- Books by Wi-Fi from Calibre or any browser

## What it cannot do

- open books with copy protection
- notes, dictionary, search inside a book
- complex EPUB layouts: tables and fixed pages are simplified

## What is tested

It runs on a computer, and all 16 tests pass. The display driver was only tested against a simulated display. Nobody has run it on the finished device yet.
