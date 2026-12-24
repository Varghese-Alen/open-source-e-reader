"""Keys, scroll dial, battery and the power latch on the e-reader control board."""
import threading
import time

PINS = {"back": 5, "select": 6, "prev": 13, "next": 19}
POWER, HOLD = 26, 4                        # HOLD keeps the battery connected; letting go switches the reader off
AS5600, ADC = 0x36, 0x4D                   # dial angle sensor; battery voltage converter
CLICK = 15.0                               # degrees of dial for one step
CURVE = ((3.30, 0), (3.60, 8), (3.70, 18), (3.75, 30), (3.80, 45), (3.90, 62), (4.00, 77), (4.10, 90), (4.18, 100))


def percent(volts):
    """rough charge of a lithium cell from its voltage"""
    if volts <= CURVE[0][0]:
        return 0
    for (v0, p0), (v1, p1) in zip(CURVE, CURVE[1:]):
        if volts <= v1:
            return round(p0 + (p1 - p0) * (volts - v0) / (v1 - v0))
    return 100


class Dial:
    """turns angles into steps. The rest position moves with the dial, so it never flickers between two steps"""

    def __init__(self, click=CLICK):
        self.click, self.rest = click, None

    def feed(self, angle):
        if self.rest is None:
            self.rest = angle
            return 0
        move = (angle - self.rest + 180) % 360 - 180
        n = int(move / self.click)
        self.rest = (self.rest + n * self.click) % 360
        return n


class Controls:
    def __init__(self, press):
        import gpiozero
        import smbus2
        self.press, self.bus, self.lock = press, smbus2.SMBus(1), threading.Lock()
        self.keys = {k: gpiozero.Button(p, pull_up=True, bounce_time=.03) for k, p in PINS.items()}
        for name, b in self.keys.items():
            b.when_pressed = lambda name=name: press(name)
        self.power = gpiozero.Button(POWER, pull_up=None, active_state=True, bounce_time=.03)
        self.power.when_pressed = lambda: press("power")
        self.dial, self.volts, self.last, self.stop = Dial(), None, time.monotonic(), False
        threading.Thread(target=self.watch, daemon=True).start()

    def angle(self):
        with self.lock:
            status = self.bus.read_byte_data(AS5600, 0x0B)
            if not status & 0x20:                       # no magnet seen
                return None
            hi, lo = self.bus.read_i2c_block_data(AS5600, 0x0C, 2)
        return ((hi << 8 | lo) & 0xFFF) * 360 / 4096

    def battery(self):
        try:
            with self.lock:
                hi, lo = self.bus.read_i2c_block_data(ADC, 0, 2)
            v = ((hi << 8 | lo) & 0xFFF) / 4096 * 3.3 * 2      # the board halves the battery voltage
            self.volts = v if self.volts is None else self.volts * .8 + v * .2
        except OSError:
            pass
        return None if self.volts is None else percent(self.volts)

    def watch(self):
        """looks at the dial 50 times a second while it moves and 12 times a second at rest"""
        while not self.stop:
            try:
                a = self.angle()
            except OSError:
                a = None
            if a is not None:
                n = self.dial.feed(a)
                for _ in range(min(abs(n), 6)):
                    self.press("down" if n > 0 else "up")
                if n:
                    self.last = time.monotonic()
            time.sleep(.02 if time.monotonic() - self.last < 3 else .08)
