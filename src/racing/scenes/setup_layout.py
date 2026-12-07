"""Row order, labels and colours shared by the setup scene and its draw helpers."""

from __future__ import annotations

TEXT = (238, 238, 238)
MUTED = (150, 150, 160)
ACCENT = (252, 152, 56)
OFF = (96, 96, 108)

TRACK_ROW = 0
SERIES_ROW = 1
MODE_ROW = 2
NETWORK_ROW = 3
BOTS_ROW = 4
BOT_NET_ROW = 5
FIRST_PLAYER_ROW = 6

SERIES_LABELS = {1: "SINGLE RACE", 3: "BEST OF 3", 5: "BEST OF 5"}
MODE_LABELS = {False: "NORMAL", True: "HOT POTATO"}
NETWORK_LABELS = {"off": "OFF", "host": "HOST", "join": "JOIN"}
