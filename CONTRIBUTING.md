# Helping with this project

Real measurements help the most.

Open an issue with:

- the step number from the [Build and test guide](docs/build-guide.md)
- the result, and how you measured it
- your display, printer, material and layer height
- a photo

Good first jobs:

- real heights of the display board and the power board
- how the display ribbon folds behind the glass
- page turn time on a Raspberry Pi Zero 2 W
- battery time

Run the software tests before you send a change:

```
cd software/tests
pip install pillow pypdfium2 numpy
python test_reader.py
```
