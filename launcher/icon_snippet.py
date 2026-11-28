# Optional: a window icon for Sky Window in the MonaOS launcher.
#
# Without this the app still shows up in the launcher, with the default icon.
# To add it, edit /system/apps/menu/app.py on the badge drive (D:\apps\menu\app.py
# on Windows) and make two small changes:
#
# 1. Add "sky_window" to the APP_ORDER tuple wherever you want the tile, e.g.
#        "focus_desk",
#        "sky_window",
#        "contacts",
#
# 2. Paste the block below after the other ICONS[...] entries (or right after
#    APP_ORDER).
#
# main.py imports app.py at boot, so keep a backup and check the syntax first:
#     uvx mpy-cross app.py
# A typo here can stop the badge from booting until it is fixed in disk mode.
#
# The launcher fills icons with the non-zero rule: the frame runs clockwise, the
# four panes run the other way so they are cut out, and the sun, cloud and hills
# run clockwise again so they are filled inside the panes.

# A four-pane window onto the sky: sun, a cloud, and hills across the bottom.
ICONS["sky_window"] = (
    (-0.42, -0.42, 0.42, -0.42, 0.42, 0.42, -0.42, 0.42),
    (-0.34, -0.34, -0.34, -0.04, -0.04, -0.04, -0.04, -0.34),
    (-0.34, 0.04, -0.34, 0.34, -0.04, 0.34, -0.04, 0.04),
    (0.04, -0.34, 0.04, -0.04, 0.34, -0.04, 0.34, -0.34),
    (0.04, 0.04, 0.04, 0.34, 0.34, 0.34, 0.34, 0.04),
    (0.28, -0.19, 0.26, -0.15, 0.23, -0.12, 0.19, -0.10, 0.15, -0.12, 0.12, -0.15,
     0.10, -0.19, 0.12, -0.23, 0.15, -0.26, 0.19, -0.28, 0.23, -0.26, 0.26, -0.23),
    (-0.30, -0.15, -0.28, -0.19, -0.25, -0.20, -0.23, -0.24, -0.21, -0.26, -0.18, -0.26,
     -0.16, -0.26, -0.14, -0.24, -0.12, -0.20, -0.09, -0.19, -0.07, -0.17, -0.07, -0.10,
     -0.30, -0.10),
    (-0.40, 0.12, -0.30, 0.14, -0.20, 0.17, -0.10, 0.20, 0.00, 0.22, 0.10, 0.23,
     0.20, 0.22, 0.30, 0.21, 0.40, 0.18, 0.40, 0.40, -0.40, 0.40),
)
