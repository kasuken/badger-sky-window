# On-device test harness: runs an app with a fake run() loop, simulated clock
# ticks and button presses, and prints chosen frames as base64 RGB565 over serial.
# The PC side (shoot.ps1) fills in the CONFIG block and decodes the output.
import sys, builtins, binascii, gc, time

# ---- CONFIG (replaced by shoot.ps1) ----
APP = "/system/apps/social_battery/__init__.py"
FRAMES = 30
STEP_MS = 33
PRESS = {}          # frame -> BUTTON name, e.g. {10: "BUTTON_LEFT"}
SHOTS = {29: "idle"}  # frame -> label
JUMPS = {}          # frame -> ms to add to the clock before that frame
SETUP = ""          # python executed before the app (e.g. to fake state)
CODE = {}           # frame -> python run in the app namespace before that frame
# ---- END CONFIG ----
# a config only has to set what it uses
PRESS = globals().get("PRESS", {})
JUMPS = globals().get("JUMPS", {})
SETUP = globals().get("SETUP", "")
CODE = globals().get("CODE", {})

if "/system" in sys.path:
    sys.path.remove("/system")
sys.path.insert(0, "/system")
for _m in ("secrets", "wifi", "fetch", "requests", "missing_details"):
    sys.modules.pop(_m, None)

clock = [time.ticks_ms()]
pressed_now = set()


def _pressed(button=None):
    return bool(pressed_now) if button is None else button in pressed_now


def _none(button=None):
    return False


badge.pressed = _pressed
badge.held = _none
badge.released = _none
_real_caselights = badge.caselights
lights = []


def _caselights(*levels):
    lights[:] = list(levels)


badge.caselights = _caselights


def pack(raw):
    try:
        import deflate, io
        buf = io.BytesIO()
        with deflate.DeflateIO(buf, deflate.ZLIB) as z:
            z.write(raw)
        return "zlib", buf.getvalue()
    except Exception as error:
        print("NO DEFLATE", error)
        return "raw", raw


def dump(label):
    kind, data = pack(bytes(screen.raw))
    print("SHOT-BEGIN", label, screen.width, screen.height, kind, len(data), "LEDS", lights)
    n = 0
    for i in range(0, len(data), 384):
        piece = data[i:i + 384]
        print("L", n, binascii.crc32(piece), binascii.b2a_base64(piece).decode().strip())
        n += 1
        time.sleep_ms(9)
    print("SHOT-END", label, n)


_cls = type(badge)
try:
    _cls.ticks = property(lambda self: clock[0])
    _cls.ticks_delta = property(lambda self: STEP_MS)
except Exception as error:
    print("TICK PATCH FAILED", error)


def fake_run(update):
    for frame in range(FRAMES):
        clock[0] += STEP_MS + JUMPS.get(frame, 0)
        pressed_now.clear()
        if frame in PRESS:
            pressed_now.add(eval(PRESS[frame], ns))
        if frame in CODE:
            exec(CODE[frame], ns)
        # the real run loop clears the screen before each frame when asked to
        if badge.default_clear is not None:
            screen.pen = badge.default_clear
            screen.clear()
        try:
            _s = time.ticks_us()
            update()
            _d = time.ticks_diff(time.ticks_us(), _s)
            if _d < 500000:
                timing[0] += _d
                timing[1] += 1
                timing[2] = max(timing[2], _d)
        except Exception as error:
            sys.print_exception(error)
            break
        if frame in SHOTS:
            dump(SHOTS[frame])
        gc.collect()
    print("FRAME avg us", timing[0] // max(1, timing[1]), "max us", timing[2], "frames", timing[1])
    return type("R", (), {"result": None})()


timing = [0, 0, 0]


builtins.run = fake_run
if SETUP:
    exec(SETUP)
ns = {"__name__": "__main__", "__file__": APP}
try:
    with open(APP) as f:
        source = f.read()
    exec(source, ns)
finally:
    if "on_exit" in ns:
        try:
            ns["on_exit"]()
        except Exception as error:
            sys.print_exception(error)
    badge.caselights = _real_caselights
    try:
        badge.caselights(0)
    except Exception:
        pass
    print("HARNESS-DONE mem", gc.mem_free())
