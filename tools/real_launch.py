# Runs Sky Window with real ticks, buttons, WiFi and secrets, from an empty cache,
# and stops it cleanly after a whole frame to dump the screen.
import builtins, os, sys, time, binascii, json
from badgeware import launch

APP = "/system/apps/sky_window"
SECONDS = 50
try:
    os.remove("/state/sky_window.json")
except OSError:
    pass


class Done(Exception):
    pass


stats = [0, 0, 0]


def real_run(update):
    # the firmware's loop as far as an app can see it: poll, draw, show
    while True:
        badge.poll()
        update()
        badge.update()


def run_for_a_while(update):
    started = time.ticks_ms()

    def wrapped():
        s = time.ticks_us()
        result = update()
        d = time.ticks_diff(time.ticks_us(), s)
        if d < 400000:
            stats[0] += d
            stats[1] += 1
            stats[2] = max(stats[2], d)
        if time.ticks_diff(time.ticks_ms(), started) > SECONDS * 1000:
            raise Done()
        return result

    return real_run(wrapped)


namespace = {"__name__": "__main__", "__file__": APP + "/__init__.py", "run": run_for_a_while}
if "/system" not in sys.path:
    sys.path.insert(0, "/system")
try:
    exec(open(APP + "/__init__.py").read(), namespace)
except Done:
    print("STOPPED cleanly")
except Exception as error:
    sys.print_exception(error)
finally:
    if "on_exit" in namespace:
        namespace["on_exit"]()
print("FRAMES", stats[1], "avg us", stats[0] // max(1, stats[1]), "max us", stats[2])
print("RTC", time.gmtime()[:6])
try:
    cached = json.load(open("/state/sky_window.json"))
    place = cached.get("place") or {}
    wx = cached.get("wx") or {}
    print("PLACE", place.get("city"), place.get("cc"), "via", place.get("src"), "offset", place.get("offset"))
    print("WX code", wx.get("code"), "t", wx.get("t"), "cloud", wx.get("cloud"), "day", wx.get("day"), "hours", len(wx.get("hours") or ()))
except Exception as error:
    print("no cache", error)
data = bytes(screen.raw)
print("SHOT-BEGIN real_launch", screen.width, screen.height, "raw", len(data), "LEDS", [])
n = 0
for i in range(0, len(data), 384):
    piece = data[i:i + 384]
    print("L", n, binascii.crc32(piece), binascii.b2a_base64(piece).decode().strip())
    n += 1
    time.sleep_ms(9)
print("SHOT-END real_launch", n)
