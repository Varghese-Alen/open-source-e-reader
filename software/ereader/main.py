"""Starts the reader.   python -m ereader --window   shows it on a computer, without any hardware."""
import argparse
import json
import queue
import time
from pathlib import Path

from .app import App
from .library import State
from .receiver import Receiver

NAP, OFF = 10 * 60, 15 * 60          # seconds without a key: show the cover, then cut the power
SWITCH_OFF = 64                      # exit code that tells ereader.service to shut the system down; the latch then lets go of the battery


def config(path):
    c = {"folders": ["~/Books"], "vcom": None, "turn": 90, "spi_hz": 12_000_000}
    if path.is_file():
        c.update(json.loads(path.read_text("utf-8")))
    c["folders"] = [Path(f).expanduser() for f in c["folders"]]
    return c


def device(c, home):
    from .controls import Controls
    from .panel import Panel
    if c["vcom"] is None:
        raise SystemExit("Set vcom in config.json first. The number is printed on the ribbon cable of the panel.")
    keys = queue.Queue()
    panel = Panel(c["vcom"], c["spi_hz"], c["turn"])
    controls = Controls(keys.put)
    app = App(c["folders"], State(home / "state.json"), battery=controls.battery, receiver=Receiver(c["folders"][0]))
    app.tone = "clean"
    panel.show(app.draw(), "clean")
    last, ready = time.monotonic(), False
    while True:
        try:
            k = keys.get(timeout=.3 if not ready else 5)
        except queue.Empty:
            quiet = time.monotonic() - last
            if not ready:
                app.ready_next()
                ready = True
            if app.screen == "send" and not app.asleep:
                if app.note and app.tone == "fast":
                    panel.show(app.draw(), "page")
                    app.tone = "page"
                if quiet < 30 * 60:
                    continue
            if not app.asleep and quiet > NAP:
                app.sleep()
                panel.show(app.draw(), "clean")
                panel.rest()
            elif app.asleep and quiet > OFF:
                panel.rest()
                raise SystemExit(SWITCH_OFF)
            continue
        last, ready = time.monotonic(), False
        again = app.key(k)
        while not keys.empty():                  # several quick turns become one drawing
            again = app.key(keys.get()) or again
        if again:
            panel.show(app.draw(), app.tone)
            if app.asleep:
                panel.rest()


def main():
    a = argparse.ArgumentParser(prog="ereader", description="E-reader")
    a.add_argument("--window", action="store_true", help="show the reader in a window on a computer")
    a.add_argument("--home", type=Path, default=Path("~/.ereader").expanduser(), help="folder for settings and reading places")
    a.add_argument("folders", nargs="*", help="book folders or Calibre libraries")
    o = a.parse_args()
    c = config(o.home / "config.json")
    if o.folders:
        c["folders"] = [Path(f).expanduser() for f in o.folders]
    if o.window:
        from .window import run
        return run(c, o.home)
    device(c, o.home)
