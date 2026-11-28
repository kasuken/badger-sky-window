"""
Sky Window: the sky outside, live on your desk.

Park the badge and leave it. It works out where it is from the public IP
address, reads the weather for that spot from Open-Meteo every 15 minutes and
paints the sky as it is right now: the sun and moon where they really are, stars
at night, clouds drifting with the wind, rain, snow, fog and lightning, and
smoke from the cabin chimney leaning the way the wind blows. A strip along the
bottom cycles through the next 12 hours, today and tomorrow.

Nothing needs pressing. Left, Middle or Right skips to the next strip, and Home
returns through the badge's normal system controls.

Network: the WiFi in secrets.py. The location comes from ipapi.co, falling back
to ipwho.is and ip-api.com, and is asked again every few hours. Optional keys in
secrets.py:
* SKY_CITY = "Amsterdam", or SKY_LAT and SKY_LON, to skip the IP lookup
* SKY_UNITS = "metric" or "imperial" (the default follows the country)
* SKY_LIGHTS = "off" to keep the case lights dark
"""

import gc
import json
import math
import os
import time
from array import array

from easing import easeOutCubic

try:
    import secrets
except ImportError:
    secrets = None

badge.mode(HIRES | VSYNC)
previous_clear = badge.default_clear
previous_antialias = screen.antialias
previous_clip = screen.clip
badge.default_clear = None
screen.antialias = image.X2

WIDTH, HEIGHT = screen.width, screen.height
FULL_SCREEN = rect(0, 0, WIDTH, HEIGHT)
BODY = font.load("/system/assets/fonts/MonaSans-Medium.af")
DISPLAY = font.load("/system/assets/fonts/DynaPuff-Medium.af")

WHITE = color.rgb(241, 245, 255)
SOFT_WHITE = color.rgb(241, 245, 255, 215)
MUTED = color.rgb(168, 186, 212)
HALO = color.rgb(2, 6, 18, 255)
HALO_SPREAD = ((-1, 0), (2, 0), (0.5, -1), (0.5, 2.5))   # fattens the text before the blur
PANEL_PEN = color.rgb(8, 13, 28, 165)
SKY_BLUE = color.rgb(121, 200, 255)
GOOD = color.rgb(95, 237, 171)
WARN = color.rgb(255, 202, 114)
ERROR = color.rgb(255, 121, 126)
VIOLET_RGB = (171, 140, 255)
AMBER = color.rgb(255, 196, 92)
SUN_HALO = color.rgb(255, 196, 92, 60)
ICON_MOON = color.rgb(236, 234, 214)
ICON_CLOUD = color.rgb(222, 230, 244)
ICON_RAIN_CLOUD = color.rgb(160, 172, 196)
ICON_DROP = color.rgb(121, 200, 255)
ICON_FOG = color.rgb(190, 200, 216)

FRAME_MS = 33
PANEL_MS = 9000             # each strip along the bottom stays this long
SLIDE_MS = 450

# ---------------------------------------------------------------- network

CACHE_DIR = "/state"
CACHE_FILE = CACHE_DIR + "/sky_window.json"
USER_AGENT = "GitHub Universe Badge 2026"
LOCATORS = (
    "https://ipapi.co/json/",
    "https://ipwho.is/",
    "http://ip-api.com/json/?fields=status,message,city,countryCode,lat,lon,offset",
)
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search?count=1&format=json&name="
WEATHER = (
    "https://api.open-meteo.com/v1/forecast?latitude=%.3f&longitude=%.3f"
    "&current=temperature_2m,apparent_temperature,relative_humidity_2m,is_day,weather_code,cloud_cover,"
    "wind_speed_10m,wind_direction_10m"
    "&hourly=temperature_2m,precipitation_probability,weather_code&forecast_hours=14"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset"
    "&forecast_days=2&timezone=auto&timeformat=unixtime&temperature_unit=%s&wind_speed_unit=%s"
)
WEATHER_EVERY_MS = 15 * 60 * 1000     # Open-Meteo refreshes its current values every 15 minutes
LOCATE_EVERY_S = 6 * 3600
RETRY_MS = 60 * 1000
NEXT_SERVICE_MS = 1500                # a failed location lookup tries the next service this soon
MAX_BACKOFF_MS = 15 * 60 * 1000
CLOCK_EVERY_MS = 6 * 60 * 60 * 1000
CLOCK_RETRY_MS = 30 * 1000
NTP_HOSTS = ("pool.ntp.org", "time.google.com", "time.cloudflare.com")
WIFI_TIMEOUT = 10
WIFI_RETRIES = 100000

try:
    os.mkdir(CACHE_DIR)
except OSError:
    pass

# ---------------------------------------------------------------- settings


def _system_secrets():
    """secrets.py on the badge drive, for keys the imported module lacks."""
    values = {}
    try:
        with open("/system/secrets.py") as handle:
            exec(handle.read(), values)
    except Exception:  # noqa: BLE001 - a broken file just means no fallback
        pass
    return values


_fallback = None


def setting(key):
    global _fallback
    value = getattr(secrets, key, None)
    if value is None or value == "":
        if _fallback is None:
            _fallback = _system_secrets()
        value = _fallback.get(key, "")
    return str(value if value is not None else "").strip()


HAS_WIFI = bool(setting("WIFI_SSID"))
if HAS_WIFI:
    try:
        import wifi
        import ntptime
    except ImportError:
        HAS_WIFI = False

UNITS = setting("SKY_UNITS").lower()
LIGHTS_ON = setting("SKY_LIGHTS").lower() not in ("off", "no", "false", "0")
CITY = setting("SKY_CITY")
FIXED = None                # a place pinned in secrets.py, never looked up
try:
    if setting("SKY_LAT") and setting("SKY_LON"):
        FIXED = {"lat": float(setting("SKY_LAT")), "lon": float(setting("SKY_LON")),
                 "city": CITY, "cc": setting("SKY_COUNTRY").upper()[:2], "offset": 0, "src": "secrets.py"}
except ValueError:
    FIXED = None
_fallback = None

# ---------------------------------------------------------------- state

place = FIXED               # {"lat", "lon", "city", "cc", "offset", "src"}
located_at = None           # epoch of the last lookup
wx = None                   # extracted weather
wx_ticks = None             # badge.ticks when wx arrived in this session
fault = None

clock_ok = time.gmtime()[0] >= 2025     # another app may have synced it since boot
next_clock = badge.ticks + CLOCK_EVERY_MS if clock_ok else 0
next_locate = 0 if FIXED is None else None
next_weather = 0
pending = None              # "clock" / "locate" / "weather": blocking call, runs next frame
wifi_started = False
locate_failures = 0
weather_failures = 0
clock_failures = 0

fake_now = None             # (epoch, ticks): a pinned clock for the screenshot harness

last_ticks = badge.ticks
last_draw = None
sky_at = None               # ticks when the sky colours were last worked out
motion = 0.0                # seconds of animation, slowed while the app catches up

panel_id = None
panel_prev = None
panel_at = badge.ticks
panel_step = 0


def ticks_diff(a, b):
    """badge.ticks counts ms since boot and never wraps, so plain subtraction is right.

    time.ticks_diff() misreads badge.ticks values on this firmware and reported
    +142 million for a 30 second gap.
    """
    return a - b


def load_cache():
    global place, located_at, wx, next_locate, next_weather
    try:
        with open(CACHE_FILE) as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        return
    if FIXED is None and type(saved.get("place")) is dict and not CITY:
        place = saved["place"]
        located_at = saved.get("located")
        if clock_ok and type(located_at) is int:
            left = LOCATE_EVERY_S - (time.time() - located_at)
            if left > 0:
                next_locate = badge.ticks + left * 1000
    if type(saved.get("wx")) is dict:
        wx = saved["wx"]
        fetched = saved.get("fetched")
        if clock_ok and type(fetched) is int and same_place(wx, place):
            left = WEATHER_EVERY_MS // 1000 - (time.time() - fetched)
            if left > 0:
                next_weather = badge.ticks + left * 1000


def save_cache():
    try:
        with open(CACHE_FILE + ".tmp", "w") as handle:
            json.dump({"place": place, "located": located_at, "wx": wx,
                       "fetched": time.time() if clock_ok else None}, handle)
        try:
            os.remove(CACHE_FILE)
        except OSError:
            pass
        os.rename(CACHE_FILE + ".tmp", CACHE_FILE)
    except OSError as error:
        print("Sky Window: couldn't cache:", error)


def same_place(weather, where):
    return (weather is not None and where is not None
            and abs(weather.get("lat", 999) - where["lat"]) < 0.1
            and abs(weather.get("lon", 999) - where["lon"]) < 0.1)


# ---------------------------------------------------------------- time


def now_utc():
    """Seconds since 1970, or None when nothing has told the badge the time."""
    if fake_now is not None:
        return fake_now[0] + ticks_diff(badge.ticks, fake_now[1]) / 1000
    if clock_ok:
        return time.time()
    if wx is not None and wx_ticks is not None:
        # Open-Meteo's own timestamp, rounded to 15 minutes, beats nothing for the sky
        return wx["at"] + ticks_diff(badge.ticks, wx_ticks) / 1000
    return None


def utc_offset():
    if wx is not None:
        return wx.get("offset", 0)
    return place.get("offset", 0) if place else 0


def local(t):
    return time.gmtime(int(t + utc_offset()))


def hhmm(t):
    lt = local(t)
    return "%02d:%02d" % (lt[3], lt[4])


DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
LONG_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# ---------------------------------------------------------------- weather words

CONDITIONS = {
    0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers", 85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Storm with hail", 99: "Storm with hail",
}
STRENGTH = {
    1: 0.3, 2: 0.5, 51: 0.3, 53: 0.5, 55: 0.75, 56: 0.4, 57: 0.7, 61: 0.45, 63: 0.7, 65: 1.0, 66: 0.5, 67: 0.9,
    71: 0.4, 73: 0.65, 75: 1.0, 77: 0.45, 80: 0.45, 81: 0.7, 82: 1.0, 85: 0.5, 86: 1.0, 95: 0.8, 96: 1.0, 99: 1.0,
}


def kind_of(code):
    if code <= 1:
        return "clear"
    if code == 2:
        return "partly"
    if code == 3:
        return "cloudy"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 57:
        return "drizzle"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    return "cloudy"


def condition(code, day):
    if not day and code == 0:
        return "Clear night"
    return CONDITIONS.get(code, "Weather code %d" % code)


def degrees(value):
    n = int(math.floor(value + 0.5))
    return "%d" % n


def compass(deg):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((deg + 22.5) // 45) % 8]


def imperial():
    if UNITS in ("imperial", "us", "f", "fahrenheit"):
        return True
    if UNITS in ("metric", "c", "celsius"):
        return False
    return bool(place) and place.get("cc") in ("US", "LR", "MM")


# ---------------------------------------------------------------- network calls


def describe(error):
    """Socket errors arrive as bare numbers; say what they mean."""
    code = error.args[0] if isinstance(error, OSError) and error.args else None
    if type(code) is int:
        if code in (-2, -3, -202):
            return "no internet (DNS failed)"
        if code in (110, 116, -110, -116):
            return "timed out"
        if code in (103, 104, 113, -103, -104, -113):
            return "connection dropped"
        return "network error %d" % code
    return str(error) or type(error).__name__


def backoff(base, failures):
    """Wait twice as long after each failure in a row, up to 15 minutes."""
    return min(MAX_BACKOFF_MS, base << min(max(0, failures - 1), 10))


def get_json(url):
    """One blocking HTTP GET, about a second on home WiFi."""
    import requests
    response = None
    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=8)
        if response.status_code != 200:
            raise OSError("HTTP %d" % response.status_code)
        return response.json()
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:  # noqa: BLE001
                pass
        gc.collect()


def make_place(lat, lon, city, cc, offset, src):
    return {"lat": float(lat), "lon": float(lon), "city": str(city or "")[:40],
            "cc": str(cc or "").upper()[:2], "offset": int(offset or 0), "src": src}


def parse_place(url, data):
    if "ipapi.co" in url:
        if data.get("error"):
            raise ValueError(str(data.get("reason") or "lookup refused"))
        off = str(data.get("utc_offset") or "+0000")
        offset = (int(off[1:3]) * 3600 + int(off[3:5]) * 60) * (-1 if off[0] == "-" else 1)
        return make_place(data["latitude"], data["longitude"], data.get("city"), data.get("country_code"),
                          offset, "ipapi.co")
    if "ipwho.is" in url:
        if data.get("success") is False:
            raise ValueError(str(data.get("message") or "lookup refused"))
        zone = data.get("timezone") or {}
        return make_place(data["latitude"], data["longitude"], data.get("city"), data.get("country_code"),
                          zone.get("offset", 0), "ipwho.is")
    if data.get("status") != "success":
        raise ValueError(str(data.get("message") or "lookup refused"))
    return make_place(data["lat"], data["lon"], data.get("city"), data.get("countryCode"),
                      data.get("offset", 0), "ip-api.com")


def url_quote(text):
    out = []
    for byte in text.encode():
        ch = chr(byte)
        out.append(ch if ch.isalpha() or ch.isdigit() or ch in "-_.~" else "%%%02X" % byte)
    return "".join(out)


def locate():
    """Find the badge: the city in secrets.py, else the public IP address."""
    global place, located_at, next_locate, locate_failures, fault, next_weather
    if CITY:
        url = GEOCODE + url_quote(CITY)
    else:
        url = LOCATORS[locate_failures % len(LOCATORS)]
    try:
        data = get_json(url)
        if CITY:
            results = data.get("results") or []
            if not results:
                raise ValueError("no place called " + CITY)
            hit = results[0]
            found = make_place(hit["latitude"], hit["longitude"], hit.get("name") or CITY,
                               hit.get("country_code"), 0, "secrets.py")
        else:
            found = parse_place(url, data)
        del data
    except (OSError, ValueError, KeyError, TypeError, IndexError, MemoryError) as error:
        print("Sky Window: location lookup failed:", url, error)
        locate_failures += 1
        if place is None:
            fault = "Can't find where you are: " + describe(error)
        rounds = locate_failures // len(LOCATORS)
        if CITY or locate_failures % len(LOCATORS) == 0:
            next_locate = badge.ticks + backoff(RETRY_MS, max(1, rounds))
        else:
            next_locate = badge.ticks + NEXT_SERVICE_MS
        return
    print("Sky Window: found", found["city"], found["cc"], "via", found["src"])
    moved = not same_place({"lat": found["lat"], "lon": found["lon"]}, place)
    place = found
    located_at = time.time() if clock_ok else None
    locate_failures = 0
    fault = None
    next_locate = None if CITY else badge.ticks + LOCATE_EVERY_S * 1000
    if moved or wx is None:
        next_weather = badge.ticks
    save_cache()


def num(value, default=0):
    return value if type(value) in (int, float) else default


def extract(data):
    cur = data["current"]
    hourly = data["hourly"]
    daily = data["daily"]
    hours = []
    for i, t in enumerate(hourly["time"]):
        hours.append((t, num(hourly["temperature_2m"][i]), num(hourly["precipitation_probability"][i]),
                      num(hourly["weather_code"][i])))
    days = []
    for i in range(len(daily["time"])):
        days.append((num(daily["weather_code"][i]), num(daily["temperature_2m_max"][i]),
                     num(daily["temperature_2m_min"][i]), num(daily["precipitation_probability_max"][i]),
                     num(daily["sunrise"][i]), num(daily["sunset"][i])))
    return {
        "at": num(cur.get("time"), 0), "t": num(cur.get("temperature_2m")), "feels": num(cur.get("apparent_temperature")),
        "rh": num(cur.get("relative_humidity_2m")), "day": num(cur.get("is_day"), 1), "code": num(cur.get("weather_code")),
        "cloud": num(cur.get("cloud_cover")), "wind": num(cur.get("wind_speed_10m")), "dir": num(cur.get("wind_direction_10m")),
        "offset": num(data.get("utc_offset_seconds")), "imperial": imperial(),
        "lat": place["lat"], "lon": place["lon"], "hours": hours, "days": days,
    }


def fetch_weather():
    global wx, wx_ticks, fault, next_weather, weather_failures
    units = imperial()
    url = WEATHER % (place["lat"], place["lon"], "fahrenheit" if units else "celsius", "mph" if units else "kmh")
    try:
        data = get_json(url)
        if data.get("error"):
            raise ValueError(str(data.get("reason") or "weather refused"))
        new = extract(data)
        del data
    except (OSError, ValueError, KeyError, TypeError, IndexError, MemoryError) as error:
        print("Sky Window: weather failed:", error)
        weather_failures += 1
        fault = "Weather " + describe(error)
        next_weather = badge.ticks + backoff(RETRY_MS, weather_failures)
        return
    wx = new
    wx_ticks = badge.ticks
    fault = None
    weather_failures = 0
    next_weather = badge.ticks + WEATHER_EVERY_MS
    save_cache()


def sync_clock():
    global clock_ok, next_clock, clock_failures
    synced = False
    host = ntptime.host
    try:
        # after a failure, ask another pool in case one is slow or rate limiting
        ntptime.host = NTP_HOSTS[clock_failures % len(NTP_HOSTS)]
        ntptime.timeout = 2
        ntptime.settime()
        synced = time.gmtime()[0] >= 2025
    except Exception as error:  # noqa: BLE001 - any NTP trouble just retries
        print("Sky Window: NTP failed:", ntptime.host, error)
    finally:
        ntptime.host = host
    if synced:
        clock_ok = True
        clock_failures = 0
        next_clock = badge.ticks + CLOCK_EVERY_MS
        return
    clock_failures += 1
    next_clock = badge.ticks + (CLOCK_EVERY_MS // 6 if clock_ok else backoff(CLOCK_RETRY_MS, clock_failures))


def network_step(now):
    """Drive the WiFi, then whatever is due. Blocking calls are announced a frame ahead."""
    global wifi_started, pending, sky_at
    if not HAS_WIFI:
        return
    if pending is not None:
        kind = pending
        pending = None
        if kind == "clock":
            sync_clock()
        elif kind == "locate":
            locate()
        else:
            fetch_weather()
        sky_at = None
        return
    try:
        if not wifi_started:
            wifi_started = True
            wifi.connect(timeout=WIFI_TIMEOUT, retries=WIFI_RETRIES)
            return
        if not wifi.is_connected():
            wifi.connect()
            return
    except Exception as error:  # noqa: BLE001 - the radio can throw anything
        print("Sky Window: WiFi trouble:", error)
        return
    if ticks_diff(now, next_clock) >= 0:
        pending = "clock"
    elif next_locate is not None and ticks_diff(now, next_locate) >= 0:
        pending = "locate"
    elif place is not None and ticks_diff(now, next_weather) >= 0:
        pending = "weather"


def wifi_text():
    if not HAS_WIFI:
        return "No WiFi set up in secrets.py"
    try:
        code, text = wifi.status()
    except Exception:  # noqa: BLE001
        return "Connecting to WiFi..."
    if code < 0:
        return text
    return "Connecting to WiFi..."


# ---------------------------------------------------------------- tiny random


_seed = [0x2F6B1D3]


def rnd():
    """0..1 from a xorshift, so scenes repeat exactly in the screenshot harness."""
    x = _seed[0]
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    _seed[0] = x & 0xFFFFFFFF
    return _seed[0] / 4294967296


# ---------------------------------------------------------------- scenery

HORIZON = 150


def back_hill_y(x):
    return 146 + math.sin(x * 0.017 + 1.2) * 8 + math.sin(x * 0.051) * 3


def front_hill_y(x):
    return 166 + math.sin(x * 0.011 + 2.6) * 10 + math.sin(x * 0.043 + 0.4) * 3


def polygon(points):
    return shape.custom(array("f", points))


def hill(fn):
    points = []
    for x in range(-4, WIDTH + 12, 8):
        points.extend((x, fn(x)))
    points.extend((WIDTH + 4, HEIGHT, -4, HEIGHT))
    return polygon(points)


BACK_HILL = hill(back_hill_y)
FRONT_HILL = hill(front_hill_y)


def deck(base, amp, phase):
    """A ceiling of cloud with a lumpy lower edge, wider than the screen so it can drift."""
    points = [-80, -2]
    for x in range(-80, WIDTH + 90, 10):
        points.extend((x, base + math.sin(x * 0.031 + phase) * amp + math.sin(x * 0.083 + phase * 2) * amp * 0.45))
    points.extend((WIDTH + 80, -2))
    return polygon(points)


DECK = deck(40, 7, 0.0)


def mist(base, phase):
    points = []
    for x in range(-60, WIDTH + 70, 12):
        points.extend((x, base + math.sin(x * 0.025 + phase) * 5))
    for x in range(WIDTH + 60, -61, -12):
        points.extend((x, base + 16 + math.sin(x * 0.02 + phase + 1) * 4))
    return polygon(points)


MISTS = tuple(mist(108 + i * 22, i * 1.9) for i in range(3))

STARS = []
for _i in range(48):
    STARS.append((rnd() * WIDTH, 3 + rnd() * 140, 0.35 + rnd() * 0.65, rnd() * 6.3, 0.6 + rnd() * 1.6))

# cumulus outline: (dx, radius) with every puff resting on one flat base
PUFFS = ((-20, 9), (-6, 14), (10, 12), (23, 8))
CLOUDS = []
for _i in range(9):
    CLOUDS.append((rnd() * (WIDTH + 120) - 60, 22 + (_i * 37) % 86, 0.7 + rnd() * 0.6, _i % 2))

PINES = ((30, back_hill_y(30), 0.8), (44, back_hill_y(44), 1.0), (56, back_hill_y(56), 0.75),
         (124, back_hill_y(124), 0.85), (226, front_hill_y(226), 1.2), (292, front_hill_y(292), 1.05),
         (306, front_hill_y(306), 0.8))
CABIN_X = 262
CABIN_Y = front_hill_y(CABIN_X) + 3

MAX_DROPS = 140
drops = []
for _i in range(MAX_DROPS):
    drops.append([rnd() * (WIDTH + 60) - 30, rnd() * HEIGHT, 0.6 + rnd() * 0.8, rnd() * 6.3])

# ---------------------------------------------------------------- sky colours

# (elevation, top of the sky, bottom of the sky); elevation runs -1 at the
# middle of the night to 0 at sunrise or sunset to 1 at the middle of the day
SKY_KEYS = (
    (-1.0, (5, 8, 24), (14, 20, 46)),
    (-0.22, (7, 11, 32), (22, 28, 62)),
    (-0.08, (24, 26, 72), (88, 62, 118)),
    (0.0, (58, 66, 134), (248, 148, 104)),
    (0.08, (70, 112, 196), (252, 194, 144)),
    (0.25, (58, 132, 222), (156, 204, 246)),
    (1.0, (38, 116, 222), (128, 192, 248)),
)
BANDS = 31
BAND_H = 6


def mix(a, b, t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def scale(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def grey(c):
    lum = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11
    return (lum * 0.97, lum, lum * 1.06)


def clamp8(v):
    return int(min(255, max(0, v)))


def pen(c, alpha=255):
    return color.rgb(clamp8(c[0]), clamp8(c[1]), clamp8(c[2]), clamp8(alpha))


def smooth(lo, hi, v):
    t = (v - lo) / (hi - lo)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t * t * (3 - 2 * t)


def sky_pair(e):
    for i in range(len(SKY_KEYS) - 1):
        e0, top0, bottom0 = SKY_KEYS[i]
        e1, top1, bottom1 = SKY_KEYS[i + 1]
        if e <= e1:
            t = (e - e0) / (e1 - e0)
            return mix(top0, top1, t), mix(bottom0, bottom1, t)
    return SKY_KEYS[-1][1], SKY_KEYS[-1][2]


class Sky:
    """Everything the painter needs. Positions are worked out every second,
    colours only when the light or the weather has moved on."""
    key = None


sky = Sky()


def solar(t):
    """(elevation -1..1, sun progress across the day 0..1 or None at night)."""
    day_now = wx["day"] if wx else 1
    days = wx["days"] if wx else ()
    if t is None or not days:
        return (0.55, 0.42) if day_now else (-0.7, None)
    r0, s0 = days[0][4], days[0][5]
    if len(days) > 1 and days[1][5] > days[1][4]:
        r1, s1 = days[1][4], days[1][5]
    else:
        r1, s1 = r0 + 86400, s0 + 86400
    if not (r0 and s0 and s0 > r0):           # polar day or night
        return (0.6, 0.5) if day_now else (-0.8, None)
    if t < r0:
        a, b, up = s0 - 86400, r0, False
    elif t < s0:
        a, b, up = r0, s0, True
    elif t < r1:
        a, b, up = s0, r1, False
    elif t < s1:
        a, b, up = r1, s1, True
    else:
        a, b, up = s1, r1 + 86400, False
    p = (t - a) / max(1, b - a)
    if up:
        return math.sin(math.pi * p), p
    return -math.sin(math.pi * p), None


SYNODIC = 29.530588853
NEW_MOON = 947182440        # 2000-01-06 18:14 UTC


def moon(t):
    """(progress across its arc 0..1 or None when down, age 0..1).

    The moon crosses the sky about 50 minutes later each day: new moon with the
    sun, full moon opposite it. Good enough for a picture of the sky.
    """
    age = ((t - NEW_MOON) / 86400 / SYNODIC) % 1.0
    days = wx["days"] if wx else ()
    if days and days[0][5] > days[0][4]:
        noon = (days[0][4] + days[0][5]) / 2
    else:
        noon = (t // 86400) * 86400 + 43200 - (wx["lon"] if wx else 0) * 240
    transit = noon + age * 86400
    best = min((transit - 86400, transit, transit + 86400), key=lambda x: abs(t - x))
    p = (t - (best - 6.2 * 3600)) / (12.4 * 3600)
    return (p if 0 < p < 1 else None), age


def noon_height(t):
    """How high the sun climbs today, as 0.35..1 of the arc, from latitude and season."""
    lat = wx["lat"] if wx else 45.0
    doy = time.gmtime(int(t))[7] if t is not None else 172
    declination = -23.44 * math.cos(2 * math.pi / 365 * (doy + 10))
    elevation = 90 - abs(lat - declination)
    return max(0.35, min(1.0, elevation / 65))


def update_sky(now):
    global sky_at
    sky_at = now
    s = sky
    t = now_utc()
    s.t = t
    s.e, s.sun_p = solar(t)
    s.moon_p, s.moon_age = moon(t) if t is not None else (None, 0.5)
    s.arc_h = (HORIZON - 34) * noon_height(t)
    key = (int(s.e * 160), id(wx), int(s.moon_age * 60))
    if key != s.key:
        s.key = key
        sky_colours(s, s.e, t)


def sky_colours(s, e, t):
    code = wx["code"] if wx else 2
    kind = kind_of(code)
    strength = STRENGTH.get(code, 1.0 if kind in ("cloudy", "fog") else 0.0)
    cloud = (wx["cloud"] if wx else 40) / 100
    wet = kind in ("drizzle", "rain", "snow", "storm")
    if wet:
        cloud = max(cloud, 0.8)
    s.kind, s.strength, s.cloud, s.wet = kind, strength, cloud, wet

    daylight = smooth(-0.16, 0.22, e)
    warm = max(0.0, 1 - abs(e) / 0.2) * (1 - cloud * 0.8)
    s.daylight, s.warm = daylight, warm
    starlight = smooth(0.05, 0.22, -e) * (1 - cloud * 0.92) * (0.0 if kind == "fog" else 1.0)
    s.starlight = starlight
    s.star_pens = [color.rgb(255, 250, 235, int(255 * starlight * level / 15)) for level in range(16)]

    top, bottom = sky_pair(e)
    overcast = cloud * 0.72 + (0.18 if wet else 0)
    top, bottom = mix(top, grey(top), overcast), mix(bottom, grey(bottom), overcast)
    dim = 1 - (0.38 if kind == "storm" else 0.2 if wet else 0) * daylight
    top, bottom = scale(top, dim), scale(bottom, dim)
    haze = mix((30, 34, 46), (196, 202, 212), daylight)
    if kind == "fog":
        top, bottom = mix(top, haze, 0.55), mix(bottom, haze, 0.75)
    s.band_rgb = [mix(top, bottom, (i / (BANDS - 1)) ** 1.4) for i in range(BANDS)]
    s.bands = [pen(c) for c in s.band_rgb]

    cloud_day = mix((246, 248, 252), (150, 158, 176), (strength if wet else 0) + (0.25 if kind == "cloudy" else 0))
    if kind == "storm":
        cloud_day = (112, 118, 136)
    cloud_rgb = mix((40, 46, 72), cloud_day, daylight)
    s.cloud_rgb = mix(cloud_rgb, (255, 170, 150), warm * 0.45)
    s.cloud_count = 0 if cloud < 0.06 else min(len(CLOUDS), 1 + int(cloud * (len(CLOUDS) - 1) + 0.5))
    # cloud sprites are drawn again only when their colours have really moved
    s.cloud_key = (s.cloud_count,) + tuple(clamp8(v) // 6 for v in s.cloud_rgb + s.band_rgb[8])
    s.deck = cloud >= 0.72
    deck_rgb = mix(s.band_rgb[3], s.cloud_rgb, 0.78)
    s.deck_pen = pen(deck_rgb)

    snowy = kind == "snow"
    back = mix((22, 30, 52), (70, 108, 122), daylight)
    front = mix((13, 20, 34), (50, 92, 78), daylight)
    if snowy:
        back = mix((64, 72, 100), (198, 208, 226), daylight)
        front = mix((84, 94, 124), (232, 238, 246), daylight)
    back = mix(back, (250, 160, 120), warm * 0.18)
    if kind == "fog":
        back, front = mix(back, haze, 0.6), mix(front, haze, 0.3)
    s.back_pen, s.front_pen = pen(back), pen(front)
    pine = scale(front, 0.72) if not snowy else mix(front, (40, 70, 60), 0.5)
    s.pine_pen = pen(pine)
    s.pine_back_pen = pen(mix(back, pine, 0.4))
    s.snow_cap = pen((240, 244, 250)) if snowy else None
    s.cabin_wall = pen(mix((40, 30, 34), (150, 96, 70), daylight))
    s.cabin_roof = pen((236, 240, 248) if snowy else mix((26, 20, 26), (110, 56, 52), daylight))
    lamp = daylight < 0.6
    s.window = pen((255, 200, 110)) if lamp else pen((70, 84, 110))
    s.window_glow = pen((255, 190, 100), 70 * (1 - daylight)) if lamp else None
    s.land_key = (clamp8(back[0]), clamp8(back[1]), clamp8(back[2]), clamp8(front[0]), clamp8(front[1]),
                  clamp8(front[2]), snowy, lamp, int(daylight * 12))

    temp_c = wx["t"] if wx else 10
    if wx and wx.get("imperial"):
        temp_c = (temp_c - 32) * 5 / 9
    s.smoke = temp_c < 16
    smoke_rgb = mix((84, 90, 112), (214, 218, 228), daylight)
    s.smoke_pens = [pen(smoke_rgb, 110 * (1 - i / 7)) for i in range(8)]

    wind = wx["wind"] if wx else 8
    if wx and wx.get("imperial"):
        wind *= 1.609
    direction = wx["dir"] if wx else 270
    # the wind blows from wx["dir"]; seen facing north, wind from the east drifts left
    drift = -math.sin(math.radians(direction))
    # straight north or south winds would park the clouds; keep them moving a little
    s.drift = drift if abs(drift) >= 0.3 else (0.3 if drift >= 0 else -0.3)
    s.wind = wind
    s.cloud_speed = 1.5 + wind * 0.25

    if kind == "snow":
        s.drop_count = int(MAX_DROPS * (0.25 + 0.55 * strength))
    elif kind == "drizzle":
        s.drop_count = int(MAX_DROPS * (0.2 + 0.25 * strength))
    elif kind in ("rain", "storm"):
        s.drop_count = int(MAX_DROPS * (0.3 + 0.7 * strength))
    else:
        s.drop_count = 0
    s.rain_pen = pen(mix((120, 140, 190), (196, 214, 240), daylight), 150 if kind != "drizzle" else 110)
    s.snow_pen = pen((248, 250, 255), 230)
    s.mist_pen = pen(mix((70, 76, 92), (214, 218, 226), daylight), 70)
    s.veil = pen(haze, 60) if kind == "fog" else None

    sun = mix((255, 132, 72), (255, 242, 200), smooth(0.0, 0.35, e))
    s.sun_core = pen(sun)
    s.sun_halo = (pen(sun, 26 * (1 - cloud * 0.7)), pen(sun, 52 * (1 - cloud * 0.7)))
    s.sun_hidden = cloud >= 0.9

    # the lit part of the moon: the bright limb, then back along the terminator,
    # an ellipse whose width follows the phase
    age = s.moon_age
    k = math.cos(2 * math.pi * age)
    s.moon_lit = (1 - k) / 2
    s.moon_alpha = 255 * (0.25 + 0.75 * (1 - daylight)) * (1 - cloud * 0.75)
    side = 1 if age < 0.5 else -1
    if wx and wx["lat"] < 0:
        side = -side
    points = []
    for a in range(-90, 91, 15):
        r = math.radians(a)
        points.extend((side * math.cos(r), math.sin(r)))
    for a in range(90, -91, -15):
        r = math.radians(a)
        points.extend((side * k * math.cos(r), math.sin(r)))
    s.moon_shape = polygon(points)

    s.storm = kind == "storm"
    s.rain_soon = False
    if wx and not wet and t is not None:
        for hour in wx["hours"]:
            if 0 <= hour[0] - t < 2 * 3600 and hour[2] >= 60:
                s.rain_soon = True


# ---------------------------------------------------------------- live painting


def band_at(y):
    return sky.band_rgb[max(0, min(BANDS - 1, int(y // BAND_H)))]


def draw_sky():
    # hard edged bands: anti-aliased edges left a faint line between each pair
    screen.antialias = image.OFF
    for i, band in enumerate(sky.bands):
        screen.pen = band
        screen.rectangle(0, i * BAND_H, WIDTH, BAND_H)
    screen.antialias = image.X2


def draw_stars(t):
    if sky.starlight <= 0.02:
        return
    pens = sky.star_pens
    for x, y, bright, phase, speed in STARS:
        screen.pen = pens[int(15 * bright * (0.6 + 0.4 * math.sin(t * speed + phase)))]
        if bright > 0.85:
            screen.rectangle(x - 0.5, y - 0.5, 2, 2)
        else:
            screen.rectangle(x, y, 1, 1)


shooting = [None, 20.0]     # (start time, x, y) of a falling star, seconds to the next


def draw_shooting_star(t, dt):
    if sky.starlight < 0.5:
        return
    if shooting[0] is None:
        shooting[1] -= dt
        if shooting[1] <= 0:
            shooting[0] = (t, 90 + rnd() * 200, 8 + rnd() * 50)
            shooting[1] = 25 + rnd() * 50
        return
    start, x0, y0 = shooting[0]
    k = (t - start) / 0.8
    if k >= 1:
        shooting[0] = None
        return
    x, y = x0 - k * 150, y0 + k * 60
    for i in range(6):
        f = i / 6
        screen.pen = color.rgb(255, 255, 240, int(220 * (1 - f) * (1 - k * 0.6)))
        screen.line(x + f * 30, y - f * 12, x + (f + 0.17) * 30, y - (f + 0.17) * 12, 1.5)


def arc_point(p):
    return 22 + p * (WIDTH - 44), HORIZON - 4 - math.sin(math.pi * p) * sky.arc_h


def draw_sun():
    if sky.sun_p is None or sky.sun_hidden:
        return
    x, y = arc_point(sky.sun_p)
    screen.pen = sky.sun_halo[0]
    screen.circle(x, y, 26)
    screen.pen = sky.sun_halo[1]
    screen.circle(x, y, 17)
    screen.pen = sky.sun_core
    screen.circle(x, y, 10)


def draw_moon():
    p = sky.moon_p
    if p is None or sky.moon_alpha < 20 or sky.moon_lit < 0.04:
        return
    x, y = arc_point(p)
    r = 8
    alpha = sky.moon_alpha
    screen.pen = color.rgb(236, 236, 214, int(alpha * 0.12))
    screen.circle(x, y, 19)
    screen.pen = pen(mix(band_at(y), (80, 84, 108), 0.45), alpha * 0.9)    # the dark side, in earthshine
    screen.circle(x, y, r)
    sky.moon_shape.transform = mat3().translate(x, y).scale(r, r)
    screen.pen = color.rgb(240, 238, 218, int(alpha))
    screen.shape(sky.moon_shape)


def draw_clouds(t):
    if sky.deck:
        DECK.transform = mat3().translate(math.sin(t * 0.04) * 50, 0)
        screen.pen = sky.deck_pen
        screen.shape(DECK)
    span = WIDTH + 140
    for i, (img, ox, base) in enumerate(cloud_imgs):
        x0, y, size, layer = CLOUDS[i]
        speed = sky.cloud_speed * (0.6 if layer == 0 else 1.0)
        x = (x0 + 70 + sky.drift * t * speed) % span - 70
        screen.blit(img, vec2(x - ox, y - base))


def draw_land():
    screen.blit(land_img, vec2(0, LAND_Y))
    screen.pen = sky.front_pen
    screen.rectangle(0, LAND_Y + LAND_H, WIDTH, HEIGHT - LAND_Y - LAND_H)


def draw_smoke(t):
    if not sky.smoke:
        return
    lean = sky.drift * min(1.0, 0.2 + sky.wind / 25)
    cx, cy = CABIN_X + 8, CABIN_Y - 26
    rise = 40 - abs(lean) * 16
    pens = sky.smoke_pens
    for i in range(7):
        a = (t * 0.22 + i / 7) % 1.0
        screen.pen = pens[int(a * 7)]
        screen.circle(cx + lean * a * 46 + math.sin(a * 7 + i) * 2.5, cy - a * rise, 1.6 + a * 6)


def draw_mist(t):
    if sky.kind != "fog":
        return
    screen.pen = sky.mist_pen
    for i, ribbon in enumerate(MISTS):
        ribbon.transform = mat3().translate(math.sin(t * 0.12 + i * 1.4) * 40, 0)
        screen.shape(ribbon)


def draw_precipitation(dt, t):
    count = sky.drop_count
    if count <= 0:
        return
    snow = sky.kind == "snow"
    drift = sky.drift * min(1.0, sky.wind / 30)
    span = WIDTH + 60
    bottom = HEIGHT + 4
    if snow:
        screen.pen = sky.snow_pen
        fall = 26 * dt
        sway = 9 * dt
        slide = drift * 22 * dt
        t13 = t * 1.3
        for i in range(count):
            d = drops[i]
            y = d[1] + fall * d[2]
            x = (d[0] + slide + math.sin(t13 + d[3]) * sway + 30) % span - 30
            if y > bottom:
                y = -10 - rnd() * 30
            d[0], d[1] = x, y
            screen.circle(x, y, 1.1 + d[2] * 0.8)
        return
    drizzle = sky.kind == "drizzle"
    screen.pen = sky.rain_pen
    speed = 150 if drizzle else 260
    slant = drift * 70
    fall = speed * dt
    slide = slant * dt
    lean = slant / speed
    length = 6 if drizzle else 13
    for i in range(count):
        d = drops[i]
        y = d[1] + fall * d[2]
        x = (d[0] + slide + 30) % span - 30
        if y > bottom:
            y = -10 - rnd() * 30
        d[0], d[1] = x, y
        k = length * d[2]
        screen.line(x, y, x + lean * k, y + k, 1.2)


lightning = [None, 4.0, ()]     # strike time, seconds to the next, bolt points


def draw_lightning(t, dt):
    if not sky.storm:
        lightning[0] = None
        return
    if lightning[0] is None or t - lightning[0] > 1.2:
        lightning[1] -= dt
        if lightning[1] <= 0:
            lightning[0] = t
            lightning[1] = 3 + rnd() * 7
            x = 40 + rnd() * 240
            points = [(x, 26)]
            y = 26
            while y < back_hill_y(x):
                y += 12 + rnd() * 10
                x += (rnd() - 0.5) * 28
                points.append((x, min(y, back_hill_y(x) + 2)))
            lightning[2] = points
    if lightning[0] is None:
        return
    age = t - lightning[0]
    if age < 0.16:
        points = lightning[2]
        for width, alpha in ((5, 70), (1.6, 255)):
            screen.pen = color.rgb(236, 230, 255, alpha)
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                screen.line(x0, y0, x1, y1, width)
    if age < 0.45:
        # a second, weaker flicker after the first flash, as real strikes do
        k = age / 0.45
        flash = (1 - k) * (0.7 + 0.3 * math.sin(age * 60))
        screen.pen = color.rgb(230, 228, 255, int(150 * max(0.0, flash)))
        screen.rectangle(0, 0, WIDTH, HEIGHT)


def flashing(t):
    return sky.storm and lightning[0] is not None and t - lightning[0] < 0.3


# ---------------------------------------------------------------- cached layers
#
# Text and shapes that change slowly are drawn once into transparent images and
# blitted each frame: text is the slow part on this badge (about 2 ms a line).

cv = screen                 # where the helpers below draw: the screen, or a layer being built
ink = None                  # set while drawing the shadow pass of a layer

LAND_Y, LAND_H = 118, 66    # the hills, trees and cabin, down to the top of the panel
land_img = None
land_drawn = None
cloud_imgs = []
clouds_drawn = None
header_img = None
header_drawn = None
panel_imgs = {}             # panel name -> (key, image)


def layer(width, height):
    img = image(int(width), int(height))
    img.antialias = image.X2
    return img


def draw_pine(x, y, size, body):
    cv.pen = body
    w, h = 7 * size, 16 * size
    cv.triangle(x - w, y - h * 0.35, x + w, y - h * 0.35, x, y - h)
    cv.triangle(x - w * 1.25, y + 1, x + w * 1.25, y + 1, x, y - h * 0.62)
    if sky.snow_cap is not None:
        cv.pen = sky.snow_cap
        cv.triangle(x - w * 0.45, y - h * 0.8, x + w * 0.45, y - h * 0.8, x, y - h)


def paint_land(oy):
    BACK_HILL.transform = mat3().translate(0, oy)
    FRONT_HILL.transform = mat3().translate(0, oy)
    cv.pen = sky.back_pen
    cv.shape(BACK_HILL)
    for x, y, size in PINES[:4]:
        draw_pine(x, y + 2 + oy, size, sky.pine_back_pen)
    cv.pen = sky.front_pen
    cv.shape(FRONT_HILL)
    for x, y, size in PINES[4:]:
        draw_pine(x, y + 3 + oy, size, sky.pine_pen)
    x, y = CABIN_X, CABIN_Y + oy
    cv.pen = sky.cabin_wall
    cv.rectangle(x - 12, y - 13, 24, 13)
    cv.rectangle(x + 6, y - 25, 4, 9)           # chimney
    cv.pen = sky.cabin_roof
    cv.triangle(x - 16, y - 12, x + 16, y - 12, x, y - 24)
    if sky.window_glow is not None:
        cv.pen = sky.window_glow
        cv.circle(x - 5, y - 6, 7)
    cv.pen = sky.window
    cv.rectangle(x - 8, y - 9, 6, 5)
    cv.pen = pen((20, 14, 16))
    cv.rectangle(x + 2, y - 9, 5, 9)


def render_land():
    global cv, land_img, land_drawn
    img = layer(WIDTH, LAND_H)
    cv = img
    try:
        paint_land(-LAND_Y)
    finally:
        cv = screen
    land_img, land_drawn = img, sky.land_key


def render_clouds():
    """One sprite per cloud, its colour mixed with the sky behind it so it can be opaque."""
    global cloud_imgs, clouds_drawn
    sprites = []
    for i in range(sky.cloud_count):
        _, y, size, depth = CLOUDS[i]
        ox = 29 * size + 3
        img = layer(60 * size + 8, 30 * size + 8)
        base = int(30 * size + 8) - 5
        rgb = mix(band_at(y - 8), sky.cloud_rgb, 0.55 if depth == 0 else 0.92)
        for colour, dy in ((scale(rgb, 0.86), 3), (rgb, 0)):
            img.pen = pen(colour)
            for dx, r in PUFFS:
                img.circle(ox + dx * size, base + dy - r * size, r * size)
            img.rectangle(ox + PUFFS[0][0] * size, base + dy - PUFFS[-1][1] * size,
                          (PUFFS[-1][0] - PUFFS[0][0]) * size, PUFFS[-1][1] * size)
        sprites.append((img, ox, base))
    cloud_imgs, clouds_drawn = sprites, sky.cloud_key


# ---------------------------------------------------------------- text and panels


def fit(text, size, typeface, max_width):
    cv.font = typeface
    width, _ = cv.measure_text(text, font_size=size)
    if width > max_width:
        size *= max_width / width
        width, _ = cv.measure_text(text, font_size=size)
    return size, width


def text_at(text, x, y, size, typeface, colour, max_width=296, align=0, shadow=True):
    """align: 0 left, 1 centre, 2 right. shadow: part of the soft halo behind header text."""
    size, width = fit(text, size, typeface, max_width)
    if align == 1:
        x -= width / 2
    elif align == 2:
        x -= width
    if ink is not None:
        # the shadow pass: dark text that render_header then blurs into a soft halo
        if shadow:
            cv.pen = ink
            for dx, dy in HALO_SPREAD:
                cv.text(text, x + dx, y + dy, size)
        return width
    cv.pen = colour
    cv.text(text, x, y, size)
    return width


def temperature(value, x, y, size, colour, align=0, shadow=True, typeface=None):
    """A number with a degree sign; DynaPuff has no degree glyph, so it comes from Mona Sans."""
    digits = value if type(value) is str else degrees(value)
    face = typeface or DISPLAY
    size_digits, width = fit(digits, size, face, 200)
    if face is DISPLAY:
        width -= size * 0.1
    cv.font = BODY
    mark = cv.measure_text("°", font_size=size * 0.62)[0]
    total = width + mark
    if align == 1:
        x -= total / 2
    elif align == 2:
        x -= total
    text_at(digits, x, y, size_digits, face, colour, 200, 0, shadow)
    text_at("°", x + width, y + (size * 0.08 if face is DISPLAY else 0), size * 0.62, BODY, colour, 40, 0, shadow)
    return total


def header_content():
    t = sky.t
    clock = None
    if t is not None and (clock_ok or fake_now is not None):
        lt = local(t)
        clock = ("%02d:%02d" % (lt[3], lt[4]), "%s %d %s" % (DAYS[lt[6]], lt[2], MONTHS[lt[1] - 1]))
    if wx is None:
        return ("waiting", clock)
    where = place["city"] if place and place.get("city") else ""
    line = where + ("  ·  " if where else "") + "feels " + degrees(wx["feels"]) + "°"
    return ("weather", degrees(wx["t"]), condition(wx["code"], wx["day"]), line, clock)


def render_header(content):
    """The header twice: dark and blurred for a halo that reads over any sky, then the text."""
    global cv, ink, header_img, header_drawn
    img = layer(WIDTH, 96)
    cv = img
    try:
        ink = HALO
        paint_header(content)
        ink = None
        img.blur(2.5)
        paint_header(content)
    finally:
        ink = None
        cv = screen
    header_img, header_drawn = img, content


def paint_header(content):
    if content[0] == "weather":
        _, temp, words, line, clock = content
        temperature(temp, 14, 2, 46, WHITE)
        text_at(words, 16, 58, 16, BODY, WHITE, 200)
        text_at(line, 16, 78, 12, BODY, SOFT_WHITE, 200)
    else:
        clock = content[1]
        text_at("Sky Window", 16, 8, 26, DISPLAY, WHITE, 200)
        text_at("The sky outside, live", 16, 44, 13, BODY, SOFT_WHITE, 200)
    if clock:
        text_at(clock[0], WIDTH - 14, 4, 26, DISPLAY, WHITE, 120, 2)
        text_at(clock[1], WIDTH - 15, 36, 12, BODY, SOFT_WHITE, 120, 2)


def status_line():
    if not HAS_WIFI:
        return "No WiFi set up in secrets.py"
    if fault:
        return fault
    try:
        connected = wifi_started and wifi.is_connected()
    except Exception:  # noqa: BLE001
        connected = False
    if not connected:
        return wifi_text()
    if place is None:
        return "Finding where you are..."
    return "Reading the sky over %s..." % (place["city"] or "you")


PANEL_X, PANEL_Y, PANEL_W, PANEL_H = 12, 180, 296, 56
PANEL_LOCAL = shape.rounded_rectangle(0, 0, PANEL_W, PANEL_H, 12)
PANEL_CLIP = rect(PANEL_X, PANEL_Y, PANEL_W, PANEL_H)
CLOUD_ICON = ((-4, 1, 3.6), (0, -2, 5.0), (4.6, 1, 3.4))
_crescent = []
for _a in range(40, 330, 20):
    _crescent.extend((math.cos(math.radians(_a)), math.sin(math.radians(_a))))
for _a in range(300, 50, -20):
    _crescent.extend((0.42 + 0.78 * math.cos(math.radians(_a)), -0.18 + 0.78 * math.sin(math.radians(_a))))
CRESCENT = polygon(_crescent)


def icon_cloud(cx, cy, s, colour):
    cv.pen = colour
    for dx, dy, r in CLOUD_ICON:
        cv.circle(cx + dx * s, cy + dy * s, r * s)
    cv.rectangle(cx - 4 * s, cy + 1 * s, 8.6 * s, 3.4 * s)


def icon_sun(cx, cy, s):
    cv.pen = SUN_HALO
    cv.circle(cx, cy, 8.5 * s)
    cv.pen = AMBER
    cv.circle(cx, cy, 5.2 * s)


def icon_moon(cx, cy, s):
    CRESCENT.transform = mat3().translate(cx, cy).scale(5.4 * s, 5.4 * s)
    cv.pen = ICON_MOON
    cv.shape(CRESCENT)


def draw_icon(code, day, cx, cy, s=1.0):
    kind = kind_of(code)
    if kind == "clear":
        (icon_sun if day else icon_moon)(cx, cy, s)
        return
    if kind == "partly":
        (icon_sun if day else icon_moon)(cx - 3 * s, cy - 3 * s, s * 0.85)
        icon_cloud(cx + 2 * s, cy + 2 * s, s, ICON_CLOUD)
        return
    if kind == "fog":
        cv.pen = ICON_FOG
        for i, (w, dx) in enumerate(((12, 0), (16, -1), (10, 2))):
            cv.rectangle(cx - w / 2 * s + dx * s, cy - 5 * s + i * 4 * s, w * s, 2 * s)
        return
    wet = kind in ("drizzle", "rain", "storm", "snow")
    icon_cloud(cx, cy - (3 * s if wet else 0), s, ICON_RAIN_CLOUD if wet else ICON_CLOUD)
    if kind in ("drizzle", "rain"):
        cv.pen = ICON_DROP
        for i in range(3 if kind == "rain" else 2):
            x = cx - 4 * s + i * 4 * s + (2 * s if kind == "drizzle" else 0)
            cv.line(x, cy + 4 * s, x - 1.5 * s, cy + 8 * s, 1.4 * s)
    elif kind == "snow":
        cv.pen = WHITE
        for i in range(3):
            cv.circle(cx - 4 * s + i * 4 * s, cy + 5.5 * s + (i % 2) * 2 * s, 1.2 * s)
    elif kind == "storm":
        cv.pen = AMBER
        cv.triangle(cx + 1 * s, cy + 1 * s, cx - 3 * s, cy + 6 * s, cx, cy + 6 * s)
        cv.triangle(cx, cy + 5 * s, cx + 3 * s, cy + 5 * s, cx - 2 * s, cy + 10 * s)


def is_day_at(t):
    if not wx:
        return True
    for day in wx["days"]:
        if day[4] <= t < day[5]:
            return True
    return False


def upcoming_hours():
    t = sky.t
    hours = wx["hours"] if wx else ()
    if t is None:
        return hours
    return [h for h in hours if h[0] + 3600 > t]


# the panels draw in their own coordinates, into a layer the size of the panel


def panel_hours():
    hours = upcoming_hours()[:11:2]
    if not hours:
        panel_message("No forecast yet", "")
        return
    w = PANEL_W / 6
    for i, (t, temp, pop, code) in enumerate(hours):
        cx = w * (i + 0.5)

        label = "Now" if i == 0 else "%02d" % local(t)[3]
        text_at(label, cx, 3, 11, BODY, MUTED, w - 4, 1, False)
        draw_icon(code, is_day_at(t + 1800), cx, 23, 0.85)
        temperature(temp, cx, 31, 14, WHITE, 1, False, BODY)
        if pop >= 30:
            text_at("%d%%" % pop, cx, 42, 10, BODY, SKY_BLUE, w - 6, 1, False)


def next_sun_event():
    t = sky.t
    if not wx or t is None:
        return None
    for day in wx["days"]:
        for label, when in (("Sunrise", day[4]), ("Sunset", day[5])):
            if when > t:
                return label, when
    return None


def cell(label, value, x, y, w=130):
    text_at(label, x, y + 3, 11, BODY, MUTED, 60, 0, False)
    text_at(value, x + w, y, 15, BODY, WHITE, w - 60, 2, False)


def panel_today():
    today = wx["days"][0] if wx["days"] else None
    speed = "mph" if wx.get("imperial") else "km/h"
    if today:
        cell("High / low", degrees(today[1]) + "° / " + degrees(today[2]) + "°", 12, 8)
    cell("Wind", "%d %s %s" % (int(wx["wind"] + 0.5), speed, compass(wx["dir"])), 154, 8)
    cell("Humidity", "%d%%" % wx["rh"], 12, 31)
    event = next_sun_event()
    if event:
        cell(event[0], hhmm(event[1]), 154, 31)


def panel_tomorrow():
    if len(wx["days"]) < 2:
        panel_message("No forecast for tomorrow", "")
        return
    code, high, low, pop, rise, _ = wx["days"][1]
    draw_icon(code, True, 30, 27, 1.8)
    day_name = LONG_DAYS[local(rise)[6]] if rise else "Tomorrow"
    text_at("Tomorrow  ·  " + day_name, 62, 8, 11, BODY, MUTED, 150, 0, False)
    text_at(CONDITIONS.get(code, "Weather"), 62, 25, 17, BODY, WHITE, 140, 0, False)
    right = PANEL_W - 14
    text_at(degrees(high) + "° / " + degrees(low) + "°", right, 8, 18, BODY, WHITE, 90, 2, False)
    text_at(("Rain %d%%" % pop) if pop >= 20 else "Dry", right, 33, 12, BODY, SKY_BLUE if pop >= 20 else MUTED,
            90, 2, False)


def panel_message(line, sub):
    cx = PANEL_W / 2
    if sub:
        text_at(line, cx, 10, 15, BODY, WHITE, PANEL_W - 24, 1, False)
        text_at(sub, cx, 32, 12, BODY, MUTED, PANEL_W - 24, 1, False)
    else:
        text_at(line, cx, 19, 15, BODY, WHITE, PANEL_W - 24, 1, False)


def panel_status():
    if wx is None:
        panel_message(status_line(), "The sky fills in as soon as the weather arrives")
        return
    panel_message(fault or "Offline", "Showing the last reading - trying again soon")


PANELS = {"hours": panel_hours, "today": panel_today, "tomorrow": panel_tomorrow, "status": panel_status}


def panel_key(name):
    t = sky.t
    return (id(wx), fault, status_line() if name == "status" else None, int(t // 600) if t is not None else 0)


def ensure_panel(name, force=False):
    """The panel's layer, drawn again only when what it shows has changed."""
    global cv
    key = panel_key(name)
    held = panel_imgs.get(name)
    if held is not None and held[0] == key and not force:
        return held[1]
    img = layer(PANEL_W, PANEL_H)
    cv = img
    try:
        img.pen = PANEL_PEN
        img.shape(PANEL_LOCAL)
        PANELS[name]()
    finally:
        cv = screen
    panel_imgs[name] = (key, img)
    return img


def panel_order():
    if wx is None:
        return ("status",)
    return ("hours", "today", "tomorrow", "status") if fault else ("hours", "today", "tomorrow")


def next_panel(now):
    global panel_id, panel_prev, panel_at
    order = panel_order()
    index = order.index(panel_id) + 1 if panel_id in order else 0
    panel_prev = panel_id
    panel_id = order[index % len(order)]
    ensure_panel(panel_id)
    panel_at = now


def refresh_layers():
    if land_img is None or sky.land_key != land_drawn:
        render_land()
    if clouds_drawn != sky.cloud_key:
        render_clouds()
    content = header_content()
    if content != header_drawn:
        render_header(content)
    if panel_id in PANELS:
        ensure_panel(panel_id)


def draw_panel(now):
    global panel_id, panel_prev
    order = panel_order()
    if panel_id not in order:
        panel_id, panel_prev = order[0], None
        ensure_panel(panel_id)
    current = panel_imgs.get(panel_id)
    if current is None:
        ensure_panel(panel_id)
        current = panel_imgs[panel_id]
    screen.clip = PANEL_CLIP

    k = min(1.0, ticks_diff(now, panel_at) / SLIDE_MS)
    previous = panel_imgs.get(panel_prev) if panel_prev != panel_id else None
    if k < 1 and previous is not None:
        e = easeOutCubic(k)
        screen.blit(previous[1], vec2(PANEL_X - e * PANEL_W, PANEL_Y))
        screen.blit(current[1], vec2(PANEL_X + (1 - e) * PANEL_W, PANEL_Y))
    else:
        screen.blit(current[1], vec2(PANEL_X, PANEL_Y))
    screen.clip = FULL_SCREEN
    draw_dots(order)


def draw_dots(order):
    n = len(order)
    if n > 1:
        x = WIDTH / 2 - (n - 1) * 4
        for i, name in enumerate(order):
            screen.pen = WHITE if name == panel_id else DIM_DOT
            screen.circle(x + i * 8, PANEL_Y - 5, 1.6)
    # network state at the far right of that row
    if pending is not None:
        pulse = 0.5 + math.sin(badge.ticks / 160) * 0.5
        screen.pen = color.rgb(*VIOLET_RGB, int(90 + pulse * 165))
    elif fault:
        screen.pen = ERROR
    elif wx_ticks is not None:
        screen.pen = GOOD
    else:
        screen.pen = WARN
    screen.circle(WIDTH - 17, PANEL_Y - 5, 2.4)


DIM_DOT = color.rgb(241, 245, 255, 90)

# ---------------------------------------------------------------- lights


def update_lights(t):
    if not LIGHTS_ON:
        return
    if flashing(t):
        badge.caselights(0.9)
    elif sky.rain_soon:
        breath = 0.5 - 0.5 * math.cos(t * 2 * math.pi / 4)
        badge.caselights(0.03 + 0.17 * breath)
    else:
        badge.caselights(0)


# ---------------------------------------------------------------- loop


def update():
    global last_ticks, last_draw, motion
    now = badge.ticks
    elapsed = max(0, min(100, ticks_diff(now, last_ticks)))
    last_ticks = now
    dt = elapsed / 1000
    motion += dt

    if badge.pressed(BUTTON_LEFT) or badge.pressed(BUTTON_RIGHT) or badge.pressed(BUTTON_SELECT):
        next_panel(now)
    elif ticks_diff(now, panel_at) >= PANEL_MS:
        next_panel(now)

    network_step(now)
    if sky_at is None or ticks_diff(now, sky_at) >= 1000:
        update_sky(now)
        refresh_layers()
    update_lights(motion)

    if last_draw is not None and ticks_diff(now, last_draw) < FRAME_MS and pending is None:
        return
    last_draw = now
    t = motion
    screen.clip = FULL_SCREEN
    draw_sky()
    draw_stars(t)
    draw_shooting_star(t, dt)
    draw_moon()
    draw_sun()
    draw_clouds(t)
    draw_land()
    draw_smoke(t)
    draw_mist(t)
    draw_precipitation(dt, t)
    draw_lightning(t, dt)
    if sky.veil is not None:
        screen.pen = sky.veil
        screen.rectangle(0, 0, WIDTH, PANEL_Y)
    screen.blit(header_img, vec2(0, 0))
    draw_panel(now)


load_cache()
update_sky(badge.ticks)
refresh_layers()
next_panel(badge.ticks)
panel_prev = None


def on_exit():
    badge.caselights(0)
    badge.default_clear = previous_clear
    screen.antialias = previous_antialias
    screen.clip = previous_clip


run(update)
