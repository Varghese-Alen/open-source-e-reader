"""The reader in a window, with the case drawn around it. For trying the software before building anything."""
import tkinter as tk

from PIL import ImageTk

from .app import App
from .library import State
from .receiver import Receiver

ALMOND, CARBON, PLUM, BED = "#D9BF98", "#23241F", "#5A2430", "#F2EADC"
BIND = {"Escape": "back", "Return": "select", "Left": "prev", "Right": "next", "Up": "up", "Down": "down", "p": "power", "space": "next"}


def run(c, home):
    app = App(c["folders"], State(home / "state.json"), battery=lambda: 82, receiver=Receiver(c["folders"][0]))
    root = tk.Tk()
    root.title("E-Reader")
    root.configure(bg=BED)
    u = min((root.winfo_screenheight() - 140) / 215, 4.6)        # dots per millimetre of the case
    can = tk.Canvas(root, width=136 * u + 60, height=215 * u + 60, bg=BED, highlightthickness=0)
    can.pack()
    o = 30

    def box(x0, y0, x1, y1, r, **k):
        r *= u
        x0, y0, x1, y1 = (o + v * u for v in (x0, y0, x1, y1))
        p = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return can.create_polygon(p, smooth=True, **k)
    box(0, 0, 136, 215, 7, fill=ALMOND)
    size = (round(118.64 * u), round(158.18 * u))
    picture = can.create_image(o + 8.68 * u, o + 8.2 * u, anchor="nw")
    keep = {}

    def show():
        keep["im"] = ImageTk.PhotoImage(app.draw().resize(size))
        can.itemconfig(picture, image=keep["im"])

    def press(k):
        if app.key(k):
            show()
            root.after(150, app.ready_next)
    for x, k in ((18, "power"), (36, "back"), (52, "select"), (68, "prev"), (84, "next")):
        i = can.create_oval(*(o + v * u for v in (x - 6, 190, x + 6, 202)), fill=PLUM if k == "power" else CARBON, outline="")
        can.tag_bind(i, "<Button-1>", lambda e, k=k: press(k))
    dial = can.create_oval(*(o + v * u for v in (96, 180, 128, 212)), fill=CARBON, outline="")
    can.tag_bind(dial, "<Button-1>", lambda e: press("up" if e.y < o + 196 * u else "down"))
    root.bind("<MouseWheel>", lambda e: press("up" if e.delta > 0 else "down"))
    root.bind("<Key>", lambda e: press(BIND[e.keysym]) if e.keysym in BIND else None)

    def watch():
        if app.screen == "send" and app.note:
            show()
        root.after(1000, watch)
    show()
    watch()
    root.mainloop()
    app.stop_receiver()
    app.shut()
