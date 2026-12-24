"""Driver for the Waveshare 7.8 inch panel with its IT8951 board, over SPI.
Command numbers and registers follow the IT8951 programming guide."""
import struct
import time

import numpy as np
from PIL import Image

RUN, SLEEP, REG_READ, REG_WRITE, LOAD, LOAD_END = 0x01, 0x03, 0x10, 0x11, 0x21, 0x22
SHOW, INFO, VCOM = 0x34, 0x302, 0x39
PACKED, BUFFER, ENGINE = 0x0004, 0x0208, 0x1224
MODES = {"clean": 0, "fast": 1, "page": 2}     # INIT, DU (black and white, no flash), GC16 (16 greys)


def pack(im):
    """8 bit grey picture -> 4 bits per dot, in the byte order the chip wants; width must divide by 4"""
    a = np.asarray(im, dtype=np.uint8) >> 4
    a = a.reshape(a.shape[0], -1, 4)
    out = np.empty(a.shape[:2] + (2,), np.uint8)
    out[..., 0] = a[..., 3] << 4 | a[..., 2]
    out[..., 1] = a[..., 1] << 4 | a[..., 0]
    return out.tobytes()


def changed(old, new):
    """box of what changed, widened to steps of 4 dots; None if nothing did"""
    from PIL import ImageChops
    b = ImageChops.difference(old, new).getbbox()
    return b and (b[0] // 4 * 4, b[1], min(new.width, -(-b[2] // 4) * 4), b[3])


class Bus:
    """SPI plus the reset and ready lines of a Raspberry Pi"""

    def __init__(self, hz, cs=8, rst=17, ready=24):
        import gpiozero
        import spidev
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz, self.spi.mode = hz, 0       # setup.sh frees the select pin, so this class drives it
        self.cs = gpiozero.OutputDevice(cs, active_high=False)
        self.rst = gpiozero.OutputDevice(rst, active_high=False)
        self.ready = gpiozero.InputDevice(ready)

    def reset(self):
        self.rst.on()
        time.sleep(.1)
        self.rst.off()
        time.sleep(.6)

    def wait(self, limit=10):
        end = time.monotonic() + limit
        while not self.ready.value:
            if time.monotonic() > end:
                raise TimeoutError("the display board does not answer; check its cable and switches")
            time.sleep(.0002)

    def send(self, preamble, data):
        self.wait()
        self.cs.on()
        try:
            self.spi.writebytes2(struct.pack(">H", preamble))
            self.wait()
            self.spi.writebytes2(data)
        finally:
            self.cs.off()

    def read(self, words):
        self.wait()
        self.cs.on()
        try:
            self.spi.writebytes2(b"\x10\x00")
            self.wait()
            self.spi.xfer2([0, 0])                  # one word that means nothing
            self.wait()
            return struct.unpack(f">{words}H", bytes(self.spi.xfer2([0] * (2 * words))))
        finally:
            self.cs.off()


class Panel:
    size = (1872, 1404)

    def __init__(self, vcom, hz=12_000_000, turn=90, bus=None):
        if not -4.0 <= vcom <= -0.3:
            raise ValueError("set vcom to the number printed on the ribbon cable of your panel, for example -1.50")
        self.bus, self.turn, self.old, self.fast, self.resting = bus or Bus(hz), turn, None, 0, False
        self.bus.reset()
        self.command(RUN)
        self.command(INFO)
        info = self.bus.read(20)
        if (info[0], info[1]) != self.size:
            raise RuntimeError(f"unexpected display size {info[0]} x {info[1]}; check the cable and the switch on the board")
        self.memory = info[2] | info[3] << 16
        self.write(PACKED, 1)
        want = round(-vcom * 1000)
        self.command(VCOM, 0)
        if self.bus.read(1)[0] != want:
            self.command(VCOM, 1, want)

    def command(self, code, *args):
        self.bus.send(0x6000, struct.pack(">H", code))
        for a in args:
            self.bus.send(0x0000, struct.pack(">H", a))

    def write(self, reg, value):
        self.command(REG_WRITE, reg, value)

    def settle(self):
        end = time.monotonic() + 10
        while True:
            self.command(REG_READ, ENGINE)
            if self.bus.read(1)[0] == 0:
                return
            if time.monotonic() > end:
                raise TimeoutError("the display did not finish")
            time.sleep(.01)

    def show(self, im, tone="page"):
        """im: portrait picture. Sends only what changed; every tenth fast change is a full one, to remove ghosts"""
        im = im.rotate(self.turn, expand=True)
        if tone == "fast":
            self.fast += 1
            if self.fast >= 10:
                tone = "page"
        box = (0, 0, *self.size)
        if self.old is not None and tone == "fast":
            box = changed(self.old, im)
            if not box:
                return
        if tone != "fast":
            self.fast = 0
        self.command(RUN)
        self.resting = False
        if tone == "clean":
            self.settle()
            self.command(SHOW, *box[:2], box[2] - box[0], box[3] - box[1], MODES["clean"])
            tone = "page"
        x, y, w, h = box[0], box[1], box[2] - box[0], box[3] - box[1]
        self.settle()
        self.write(BUFFER + 2, self.memory >> 16)
        self.write(BUFFER, self.memory & 0xFFFF)
        self.command(LOAD, 0 << 8 | 2 << 4 | 0, x, y, w, h)      # little endian, 4 bits per dot, no turn
        self.bus.send(0x0000, pack(im.crop(box)))
        self.command(LOAD_END)
        self.command(SHOW, x, y, w, h, MODES[tone])
        self.old = im

    def rest(self):
        """display board sleeps; the picture stays without power"""
        if self.resting:                                # a sleeping board does not answer
            return
        self.settle()
        self.command(SLEEP)
        self.resting = True
