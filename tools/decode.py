"""Turn the harness serial log into PNG screenshots (RGB565 -> PNG)."""
import base64
import binascii
import sys
import zlib
from pathlib import Path

from PIL import Image

log = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace").splitlines()
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
swap = len(sys.argv) > 3 and sys.argv[3] == "swap"

current = None
for line in log:
    if line.startswith("SHOT-BEGIN"):
        parts = line.split()
        current = {"label": parts[1], "w": int(parts[2]), "h": int(parts[3]), "kind": parts[4],
                   "size": int(parts[5]), "lines": {}, "leds": line.split("LEDS", 1)[1].strip()}
    elif line.startswith("SHOT-END") and current:
        count = int(line.split()[2])
        bad = [i for i in range(count) if i not in current["lines"]]
        if bad:
            print("PATCHED", current["label"], "missing lines", bad[:10])
            if current["kind"] != "raw" or len(bad) > 6:
                current = None
                continue
        data = b"".join(current["lines"].get(i, b"\x1f\xf8" * 192) for i in range(count))
        data = data[:current["size"]]
        raw = zlib.decompress(data) if current["kind"] == "zlib" else data
        w, h = current["w"], current["h"]
        img = Image.new("RGB", (w, h))
        px = img.load()
        for y in range(h):
            for x in range(w):
                i = (y * w + x) * 2
                v = raw[i] | (raw[i + 1] << 8)
                if swap:
                    v = ((v & 0xFF) << 8) | (v >> 8)
                r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
                px[x, y] = (r * 255 // 31, g * 255 // 63, b * 255 // 31)
        img = img.resize((w * 2, h * 2), Image.NEAREST)
        path = out / f"{current['label']}.png"
        img.save(path)
        print("saved", path, "leds", current["leds"])
        current = None
    elif current is not None and line.startswith("L "):
        try:
            _, n, crc, b64 = line.split(" ", 3)
            piece = base64.b64decode(b64.strip())
            if binascii.crc32(piece) & 0xFFFFFFFF == int(crc) & 0xFFFFFFFF:
                current["lines"][int(n)] = piece
        except Exception:
            pass
    elif line.strip():
        print("LOG", line[:300])
