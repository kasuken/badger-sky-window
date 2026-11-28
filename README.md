<p align="center">
  <img src="docs/banner.png" alt="Sky Window: the sky outside, live on your GitHub Universe 2026 badge, located by IP and painted from real weather" width="100%">
</p>

<p align="center">
  <img alt="MicroPython 1.29" src="https://img.shields.io/badge/MicroPython-1.29-2B2728?logo=micropython&logoColor=white">
  <img alt="Badger 2350" src="https://img.shields.io/badge/hardware-Badger%202350%20(RP2350)-AB8CFF">
  <img alt="MonaOS 4.0" src="https://img.shields.io/badge/MonaOS-4.0-5FEDAB">
  <img alt="No API keys" src="https://img.shields.io/badge/API%20keys-none-79C8FF">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-FFCA72">
</p>

<p align="center">
  <b>A window on your desk that looks outside.</b><br>
  Sky Window works out where your badge is from its public IP, reads the weather for that spot<br>
  and paints the sky as it is right now. No buttons, no setup, no API keys: open it and leave it.
</p>

<p align="center">
  <a href="#-install">Install</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-what-you-see">What you see</a> ·
  <a href="#%EF%B8%8F-configuration">Configuration</a> ·
  <a href="#-firmware-notes-for-badge-hackers">Firmware notes</a> ·
  <a href="#-testing-on-the-device">Testing</a>
</p>

---

<p align="center">
  <img src="docs/tour.gif" alt="A tour of Sky Window: a clear day, a sunset, a starry night, rain, snow, a thunderstorm, fog, and the today and tomorrow strips" width="560">
</p>

## ✨ Features

- 📍 **Finds itself.** Your location comes from the public IP address, with three services to fall back on. You can also pin a city in `secrets.py`.
- ☀️ **A real sun and moon.** The sun follows today's sunrise and sunset, climbing as high as it really does for your latitude and season. The moon crosses the sky at its real time and shows its real phase.
- 🌦️ **Weather you can read from across the room.** Clear skies, scattered clouds, an overcast ceiling, drizzle, rain, snow (the hills turn white), fog and thunderstorms with lightning.
- 🌬️ **Wind you can see.** Clouds drift with the real wind direction and speed. When it's cold, the cabin's chimney smoke leans the same way.
- 🌙 **Night that feels like night.** Stars come out and twinkle, with an occasional shooting star, and the cabin window lights up.
- 🗓️ **A forecast strip.** Every 9 seconds the bottom strip switches between the next 12 hours, today (high and low, wind, humidity, next sunrise or sunset) and tomorrow.
- 🕒 **A clock with no setup.** The time comes from NTP. The weather service supplies your UTC offset, so the time zone and daylight saving are always right.
- 💡 **Case lights.** They flash with each lightning strike and breathe slowly when rain is likely within two hours.
- 📴 **Shows something straight away.** The last location and forecast are cached, so the sky appears as soon as the app opens. If the network goes away, it keeps showing the last reading and says so.

## 📸 Screenshots

All screenshots are real frames captured from the badge's framebuffer over USB serial. The weather in them is demo data for Amsterdam.

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/framed/01_clear_day.png" alt="A mostly clear day with the sun high and a few clouds" width="380"><br><b>Mostly clear, noon</b><br><sub>The sun at its real height for late November, with the next 12 hours below</sub></td>
    <td align="center" width="50%"><img src="docs/framed/04_sunset.png" alt="Partly cloudy sunset with the sun setting behind the hills" width="380"><br><b>Sunset</b><br><sub>The sun drops behind the hills and the clouds turn pink</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/framed/05_night.png" alt="Clear night with stars, the waning moon and a shooting star" width="380"><br><b>Clear night</b><br><sub>Stars, the waning gibbous moon, a shooting star and a lit window</sub></td>
    <td align="center"><img src="docs/framed/06_rain.png" alt="Rain slanting in a westerly wind" width="380"><br><b>Rain</b><br><sub>Slanting with the wind, with the chance of rain for each hour</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/framed/07_snow.png" alt="Snow falling on white hills and snow-capped trees" width="380"><br><b>Snow</b><br><sub>Swaying flakes, white hills and snow on the roof</sub></td>
    <td align="center"><img src="docs/framed/08_storm.png" alt="A thunderstorm with a lightning bolt, case lights flashing" width="380"><br><b>Thunderstorm</b><br><sub>Lightning, a flash with a flicker after it, and the case lights</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/framed/09_fog.png" alt="Morning fog with drifting mist over faded hills" width="380"><br><b>Fog</b><br><sub>Drifting mist and faded hills</sub></td>
    <td align="center"><img src="docs/framed/10_overcast.png" alt="An overcast sky with a grey cloud ceiling" width="380"><br><b>Overcast</b><br><sub>A grey ceiling with lower clouds drifting under it</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/framed/02_today.png" alt="The today strip: high and low, wind, humidity and sunset" width="380"><br><b>Today</b><br><sub>High and low, wind and direction, humidity, next sunrise or sunset</sub></td>
    <td align="center"><img src="docs/framed/03_tomorrow.png" alt="The tomorrow strip: light rain, 5 and -1 degrees, rain 80 percent" width="380"><br><b>Tomorrow</b><br><sub>Conditions, high and low, chance of rain</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/framed/11_loading.png" alt="First launch: reading the sky" width="380"><br><b>First launch</b><br><sub>Says what it's doing until the first forecast arrives</sub></td>
    <td align="center"><img src="docs/screenshots/12_launcher.png" alt="The Sky Window tile in the MonaOS launcher" width="200"><br><b>In the launcher</b><br><sub>With the optional window icon</sub></td>
  </tr>
</table>

## 🚀 Install

You need a GitHub Universe 2026 badge, a USB-C cable and WiFi. Nothing needs to be installed on your computer, and no accounts or API keys are needed.

1. **Put the badge in disk mode.** Open **Mass Storage** from the launcher. The badge restarts and appears as a USB drive called `BADGER`.
2. **Copy the app.** Copy the [`sky_window`](sky_window) folder from this repository into the `apps` folder on the drive, so you end up with `apps/sky_window/__init__.py`.
3. **Check that `secrets.py`** in the root of the drive has your WiFi:

   ```python
   WIFI_SSID = "your-network"
   WIFI_PASSWORD = "your-password"
   ```

4. **Eject the drive** and press the badge's reset button. It starts back up in normal mode.
5. Open **Sky Window** from the launcher. The first forecast takes a few seconds after the WiFi connects.
6. *Optional:* give the app its window icon in the launcher with the snippet in [`launcher/icon_snippet.py`](launcher/icon_snippet.py). Without it, the app shows up with the default icon.

> [!TIP]
> If the IP lookup puts you in the wrong city (common on a VPN or mobile data), add `SKY_CITY = "Your City"` to `secrets.py`. Sky Window looks the city up once with Open-Meteo's geocoder and stops asking where you are.

## 🧠 How it works

```mermaid
flowchart LR
    A[Launch] --> B[Cached sky<br>shown at once]
    B --> C[WiFi]
    C --> D[Clock<br>NTP]
    D --> E{Location}
    E -->|SKY_CITY set| F[Open-Meteo<br>geocoder]
    E -->|otherwise| G[ipapi.co → ipwho.is<br>→ ip-api.com]
    F --> H[Open-Meteo<br>forecast, 1.5 KB]
    G --> H
    H --> I[Paint the sky]
    H -. every 15 min .-> H
    G -. every 6 h .-> G
```

- **Location.** Sky Window asks ipapi.co where the badge's public IP is. If that fails, it tries ipwho.is a moment later, then ip-api.com, and after that backs off, doubling the wait up to 15 minutes. It asks again every 6 hours, so a badge carried to another city catches up. The last answer is cached, so a failed lookup never blanks the screen.
- **Weather.** One request to [Open-Meteo](https://open-meteo.com) (free, no key) returns the current conditions, the next 14 hours, today and tomorrow, sunrise and sunset, and your UTC offset, in about 1.5 KB. It runs every 15 minutes, which is how often Open-Meteo updates its current values.
- **Units.** Celsius and km/h, or Fahrenheit and mph in the United States, Liberia and Myanmar. `SKY_UNITS` overrides it.
- **The sun.** It moves along an arc between today's sunrise and sunset. The arc's height comes from your latitude and the sun's declination for the date, so a winter sun stays low. The sky's colour follows a scale from the middle of the night through the blue hour and sunrise to midday. Cloud cover greys it, rain dims it and fog washes it out.
- **The moon.** Its phase comes from the date, counted from a known new moon, and it crosses the sky about 50 minutes later each day. That makes its position an approximation, but a good one. The lit part is drawn as a real phase shape (limb plus terminator), mirrored in the southern hemisphere.

## 🌤️ What you see

| Weather | On the screen |
| --- | --- |
| Clear / mostly clear | Sun or moon and stars; a cloud or two when mostly clear |
| Partly cloudy | Cumulus clouds drifting with the wind, about one for every 12% of cloud cover |
| Overcast | A grey cloud ceiling with lower clouds under it, and the sun hidden |
| Fog | Drifting mist bands and faded hills |
| Drizzle / rain / showers | Short or long streaks, slanting with the wind, heavier with the intensity |
| Snow | Swaying flakes, white hills and snow-capped trees |
| Thunderstorm | Heavy rain, a dark sky and lightning every 3 to 10 seconds |

| When | Case lights |
| --- | --- |
| Lightning strike | A bright flash |
| Rain likely (60% or more) within two hours, and dry now | Slow breathing |
| Otherwise | Off |

## 🎮 Controls

None are needed. If you want them:

| Button | What it does |
| --- | --- |
| Left, Middle or Right | Skip to the next strip at the bottom |
| Home | Back to the launcher |

## ⚙️ Configuration

Everything except the WiFi is optional.

| Key in `secrets.py` | What it does |
| --- | --- |
| `WIFI_SSID`, `WIFI_PASSWORD` | Required. You can also set them in the badge's **Settings** app. |
| `SKY_CITY` | A city name, e.g. `"Amsterdam"`. Skips the IP lookup. |
| `SKY_LAT`, `SKY_LON` | Exact coordinates, which skip every lookup. `SKY_CITY` is then just the label shown. |
| `SKY_UNITS` | `"metric"` or `"imperial"`. By default it follows your country. |
| `SKY_LIGHTS` | `"off"` keeps the case lights dark. |

**Files on the badge:** the last location and forecast are cached in `/state/sky_window.json`.

**Where data goes:** the IP lookup services see your badge's public IP address, which is how they work. Open-Meteo receives the coordinates they return, rounded to three decimals. The clock comes from `pool.ntp.org`, `time.google.com` or `time.cloudflare.com`. There is no telemetry and nothing else is sent anywhere.

## ⚡ Keeping it smooth

A full-screen animation on a microcontroller has a tight budget, so Sky Window splits the picture into layers. It runs at about 36 frames per second on a clear night (27.7 ms per frame in a real run) and about 27 in heavy rain (around 36 ms).

| Drawn every frame | Drawn into a cached image, then blitted |
| --- | --- |
| Sky gradient, stars, sun, moon, rain, snow, lightning, smoke, mist | The hills, trees and cabin (when the light changes) |
| Cloud positions | Each cloud's sprite (when its colours change) |
| | The header text with its blurred halo (once a minute) |
| | Each forecast strip (when the data changes) |

The first version drew everything every frame and took about 80 ms per frame. The numbers that drove the split, measured on the badge:

| Operation | Cost |
| --- | --- |
| One line of vector text | ~1.8 ms |
| Measuring a line of text | ~0.07 ms |
| Blitting a 70×36 sprite | ~0.7 ms |
| Blitting a 320×100 transparent layer | ~8 ms |
| Blitting a full-screen image | ~11 ms |
| 100 anti-aliased lines | ~3.4 ms |

Sky colours are worked out only when the light has moved on noticeably (or the weather changes), not every frame.

## 🔧 Firmware notes for badge hackers

Things about the Universe 2026 firmware (MicroPython 1.29, MonaOS 4.0) that came up while building this. See also the notes in [Focus Desk](https://github.com/kasuken/badger-focus-desk#-firmware-notes-for-badge-hackers), especially the `time.ticks_diff()` one.

<details>
<summary><b><code>image.clear()</code> with a transparent pen does nothing</b></summary>

`clear()` blends the pen over the image, so a fully transparent pen leaves the old content in place. To start a cached layer again, make a new `image(w, h)`, which starts fully transparent. Blending, `screen.clip` and shape transforms all work as expected when drawing into an image and blitting it.
</details>

<details>
<summary><b>DynaPuff has no degree sign</b></summary>

`screen.measure_text("°")` returns a width of 0 in `DynaPuff-Medium.af`, and nothing is drawn. Mona Sans has it, so Sky Window draws the digits in DynaPuff and the degree sign in Mona Sans.
</details>

<details>
<summary><b><code>image.blur(radius)</code> makes cheap soft shadows</b></summary>

Draw the text in a dark colour (four slightly offset copies make it thicker), blur the layer, then draw the text again on top. A 320×96 layer blurs in about 38 ms, which is fine for something redrawn once a minute. It keeps white text readable over a white cloud.
</details>

<details>
<summary><b>Exceptions raised in <code>micropython.schedule</code> callbacks don't stop the app</b></summary>

A `KeyboardInterrupt` raised from a scheduled timer callback is printed, but it doesn't interrupt the code running in the foreground. To stop an app after a while in a test, wrap its update function and raise from there instead (see [`tools/real_launch.py`](tools/real_launch.py)).
</details>

<details>
<summary><b><code>run</code> isn't a builtin</b></summary>

Apps call `run(update)`, but `run` is supplied by the firmware's `launch()`, not found in `builtins`. A test that runs an app outside `launch()` has to provide its own `run`.
</details>

## 🧪 Testing on the device

[`tools/`](tools) has the same small harness as Focus Desk, for developing badge apps from a PC over USB serial:

- [`shoot.ps1`](tools/shoot.ps1) uploads [`harness_template.py`](tools/harness_template.py) with a config, runs the app through a fake `run()` loop, and saves screenshots as PNGs via [`decode.py`](tools/decode.py). It can inject code into the app at any frame, which is how the screenshots get their demo weather and a fixed time of day.
- [`real_launch.py`](tools/real_launch.py) deletes the cache and runs the app for 50 seconds with the real clock, WiFi and secrets. It then reports where the badge found itself and what weather came back, prints frame timings, and dumps the last frame.
- [`examples/`](tools/examples) has the configs: [`cfg_scenes.py`](tools/examples/cfg_scenes.py) produced every sky in this README, [`cfg_profile.py`](tools/examples/cfg_profile.py) times each drawing step, and [`cfg_launcher.py`](tools/examples/cfg_launcher.py) shoots the launcher tile.

```powershell
# needs uv (https://docs.astral.sh/uv/); the badge on COM6, in normal or disk mode
.\tools\shoot.ps1 -Config .\tools\examples\cfg_scenes.py -Out .\docs\screenshots -Port COM6
uv run --with pillow python tools\make_assets.py   # rebuild the banner, mockups and GIF
```

## 🗂️ Repository layout

```
sky_window/__init__.py      the app: copy this folder to apps/ on the badge
launcher/icon_snippet.py    optional window icon for the MonaOS launcher
tools/                      on-device screenshot harness, profiler and asset builder
docs/                       banner, screenshots, framed mockups, tour GIF
```

## 💡 Ideas

- Dim the backlight at night with `badgeware.set_backlight()` and the light sensor.
- Air quality from Open-Meteo's free air-quality API, shown as haze.
- Seasonal scenery: autumn colours, a snowman after a snowy day.

Pull requests are welcome. Run the harness examples on a real badge before sending one.

## 📄 License

[MIT](LICENSE) © Emanuele Bartolesi

Not affiliated with or endorsed by GitHub. Weather data by [Open-Meteo](https://open-meteo.com) (CC BY 4.0). GitHub Universe and the badge's built-in apps and artwork belong to their respective owners.
