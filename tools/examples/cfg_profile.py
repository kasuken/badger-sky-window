# Times each drawing step on a rainy afternoon and a clear night.
APP = "/system/apps/sky_window/__init__.py"
FRAMES = 40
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
PROFILE = '''
import time
def _tm(name, fn, *a):
    s = time.ticks_us()
    for i in range(10):
        fn(*a)
    print("T", label, name, time.ticks_diff(time.ticks_us(), s) // 10)
for _name, _fn, _args in (("sky", draw_sky, ()), ("stars", draw_stars, (1.0,)), ("moon", draw_moon, ()),
                          ("sun", draw_sun, ()), ("clouds", draw_clouds, (1.0,)), ("land", draw_land, ()),
                          ("smoke", draw_smoke, (1.0,)), ("precip", draw_precipitation, (0.03, 1.0)),
                          ("header_blit", lambda: screen.blit(header_img, vec2(0, 0)), ()), ("panel", draw_panel, (badge.ticks,)),
                          ("update_sky_pos", update_sky, (badge.ticks,)), ("colours", sky_colours, (sky, sky.e, sky.t)),
                          ("render_land", render_land, ()), ("render_clouds", render_clouds, ()),
                          ("render_header", render_header, (header_content(),)), ("render_panel", ensure_panel, ("hours", True))):
    _tm(_name, _fn, *_args)
'''
CODE = {
    5: SCENE + "scene(14.0, 63, 100, 7, 26, 270, [90]*14); label = 'rain'",
    10: PROFILE,
    15: "scene(23.5, 0, 0, -1, 4, 60); label = 'night'",
    20: PROFILE,
}
SHOTS = {}
