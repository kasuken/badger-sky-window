# Every kind of sky in one run, on demo weather for Amsterdam on 28 Nov 2026.
APP = "/system/apps/sky_window/__init__.py"
FRAMES = 300
STEP_MS = 33

SCENE = '''
BASE = 1795820400  # 28 Nov 2026 00:00 in Amsterdam (UTC+1)
def scene(hour, code, cloud, temp, wind=9, direction=250, pops=None, tomorrow=(61, 5, -1, 80)):
    global wx, place, fake_now, sky_at, HAS_WIFI, wx_ticks, fault, panel_id, panel_prev, panel_at
    HAS_WIFI = False
    place = {"lat": 52.37, "lon": 4.90, "city": "Amsterdam", "cc": "NL", "offset": 3600, "src": "demo"}
    now = BASE + int(hour * 3600)
    start = now - now % 3600
    hours = []
    for i in range(14):
        t = start + i * 3600
        p = pops[i] if pops else 0
        hours.append((t, temp + 2.2 * math.sin((t - BASE - 9 * 3600) / 86400 * 6.283), p, code if i < 5 else tomorrow[0] if p > 40 else code))
    rise, set_ = BASE + 8 * 3600 + 19 * 60, BASE + 16 * 3600 + 32 * 60
    days = [(code, temp + 3, temp - 3, max(pops) if pops else 0, rise, set_),
            (tomorrow[0], tomorrow[1], tomorrow[2], tomorrow[3], rise + 86400 + 80, set_ + 86400 - 50)]
    day = 1 if rise <= now < set_ else 0
    wx = {"at": now, "t": temp, "feels": temp - 3, "rh": 78, "day": day, "code": code, "cloud": cloud,
          "wind": wind, "dir": direction, "offset": 3600, "imperial": False, "lat": 52.37, "lon": 4.90,
          "hours": hours, "days": days}
    wx_ticks = badge.ticks
    fault = None
    fake_now = (now, badge.ticks)
    sky_at = None
    panel_id, panel_prev, panel_at = "hours", None, badge.ticks
def show(name):
    global panel_id, panel_prev, panel_at
    panel_id, panel_prev, panel_at = name, None, badge.ticks
'''
RAIN_POPS = [90, 90, 80, 70, 60, 40, 30, 20, 10, 10, 10, 20, 30, 40]
CODE = {
    0: SCENE + "scene(12.0, 1, 15, 6, 11, 250, [0]*6 + [10, 20, 40, 60, 70, 80, 80, 70])",
    31: "show('today')",
    34: "show('tomorrow')",
    40: "scene(16.3, 2, 35, 4, 8, 240)",
    75: "scene(23.5, 0, 0, -1, 4, 60); shooting[0] = None; shooting[1] = 0.2",
    110: "scene(14.0, 63, 100, 7, 26, 270, %r)" % RAIN_POPS,
    145: "scene(10.0, 73, 100, -2, 12, 40, [80]*14, (3, 1, -4, 10))",
    180: "scene(17.2, 95, 100, 12, 30, 220, [90]*6 + [50]*8); lightning[1] = 99",
    205: "lightning[1] = 0.01",
    212: "scene(8.6, 45, 100, 1, 3, 180)",
    245: "scene(13.0, 3, 100, 3, 14, 300)",
    275: "wx = None; fake_now = None; fault = None; sky_at = None; status_line = lambda: 'Reading the sky over Amsterdam...'; show('status')",
}
SHOTS = {
    30: "01_clear_day", 33: "02_today", 36: "03_tomorrow", 70: "04_sunset", 92: "05_night",
    140: "06_rain", 175: "07_snow", 208: "08_storm", 240: "09_fog", 270: "10_overcast", 290: "11_loading",
}
