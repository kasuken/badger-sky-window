# The MonaOS launcher with the Sky Window tile selected (needs launcher/icon_snippet.py installed).
APP = "/system/apps/menu/__init__.py"
FRAMES = 120
STEP_MS = 33
PRESS = {}
SHOTS = {119: "12_launcher"}
JUMPS = {}
SETUP = "import sys\nfor _n in ('ui','icons','gallery','app','silhouettes','achievements','celebration','opening','mona3d','mona'):\n    sys.modules.pop(_n, None)"
CODE = {40: "apps.select([i for i, a in enumerate(apps.apps) if getattr(a, 'slug', '') == 'sky_window'][0])\nprint('ACTIVE', apps.active.name, apps.active_index)"}

