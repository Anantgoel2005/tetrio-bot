"""
config.py — Central configuration for the TETR.IO bot.
Run calibrate.py first to set your board region.
"""

import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

# ── Default configuration ────────────────────────────────────────────────────
DEFAULT_CONFIG = {
    # Pixel region of the 20x10 board on screen: [left, top, right, bottom]
    "board_region": [0, 0, 0, 0],

    # Pixel region of the HOLD preview box: [left, top, right, bottom]
    "hold_region": [0, 0, 0, 0],

    # Pixel regions of the 5 NEXT preview boxes (list of [l,t,r,b])
    "next_regions": [[0, 0, 0, 0]] * 5,

    # TETR.IO default keybindings (pynput key names)
    "keys": {
        "left":       "left",
        "right":      "right",
        "rotate_cw":  "x",
        "rotate_ccw": "z",
        "rotate_180": "a",
        "soft_drop":  "down",
        "hard_drop":  "space",
        "hold":       "c",
    },

    # Delay between key presses in seconds
    "key_delay":  0.012,   # 12 ms between individual keys
    "move_delay": 0.010,   # 10 ms between horizontal moves
    "think_delay": 0.015,  # 15 ms after piece spawn before acting

    # AI heuristic weights — tuned for 9-0 stacking (line-clear focus)
    "weights": {
        "complete_lines":      10.0,   # massive reward for actual clears
        "tetris_ready":         4.0,   # reward rows with 9/9 non-well cells filled
        "row_density":          0.8,   # exponential reward for near-complete rows
        "aggregate_height":    -0.51,  # keep stack low
        "holes":               -8.0,   # holes block all future clears
        "bumpiness":           -0.20,  # flat non-well surface
        "well_depth":           0.8,   # reward a deep I-piece well
        "well_contamination":  -3.0,   # penalise blocks in the well column
        "tetris_bonus":         8.0,   # extra per-line reward when I clears lines
        "danger":               5.0,   # extra penalty per row above height 15
    },

    # Which column to keep open as the I-piece well (0=left, 9=right)
    "well_col": 9,

    # Lookahead depth (0 = current piece only, 1 = also evaluate next piece)
    "lookahead": 1,

    # Screen capture FPS limit
    "capture_fps": 30,

    # TETR.IO piece colors in BGR (OpenCV) — default skin
    # Format: [B_min, G_min, R_min, B_max, G_max, R_max]
    "piece_colors": {
        "I": [180, 150,  30, 255, 220,  80],   # Cyan
        "J": [ 80,  50, 150, 150, 110, 240],   # Blue
        "L": [ 20, 100, 180,  80, 170, 255],   # Orange
        "O": [ 20, 180, 180,  80, 255, 255],   # Yellow
        "S": [ 30, 180,  30, 100, 255, 100],   # Green
        "T": [140,  30, 120, 220,  90, 200],   # Purple
        "Z": [ 30,  30, 180, 100,  90, 255],   # Red
    },
}


def load() -> dict:
    """Load config from disk, falling back to defaults for missing keys."""
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            saved = json.load(f)
        cfg.update(saved)
    return cfg


def save(cfg: dict) -> None:
    """Persist config to disk."""
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)
    print(f"[config] Saved to {CONFIG_FILE}")


def is_calibrated(cfg: dict) -> bool:
    """Return True if the board region has been calibrated."""
    r = cfg["board_region"]
    return r[2] > r[0] and r[3] > r[1]
