"""
input_controller.py — Converts AI decisions into TETR.IO key presses.

Move sequence (reliable left-wall approach):
  1. (Optional) Hold
  2. Rotate to target rotation at spawn (no wall, no kick issues)
  3. DAS to LEFT WALL  (press left × 12 — always reaches wall regardless of piece)
  4. Press RIGHT × target_col  (target_col = leftmost mino column from AI)
  5. Hard drop
"""

from __future__ import annotations
import time
from pynput.keyboard import Controller, Key, KeyCode
import config as cfg_mod


def _parse_key(name: str):
    special = {
        "left":  Key.left, "right": Key.right,
        "up":    Key.up,   "down":  Key.down,
        "space": Key.space, "shift": Key.shift,
    }
    return special.get(name, KeyCode.from_char(name))


class InputController:
    def __init__(self):
        self.kbd = Controller()
        self._reload()

    def _reload(self):
        cfg = cfg_mod.load()
        k = cfg["keys"]
        self.key_left       = _parse_key(k["left"])
        self.key_right      = _parse_key(k["right"])
        self.key_rotate_cw  = _parse_key(k["rotate_cw"])
        self.key_rotate_ccw = _parse_key(k["rotate_ccw"])
        self.key_180        = _parse_key(k["rotate_180"])
        self.key_hard_drop  = _parse_key(k["hard_drop"])
        self.key_hold       = _parse_key(k["hold"])
        self.key_delay      = cfg["key_delay"]
        self.move_delay     = cfg["move_delay"]
        self.think_delay    = cfg["think_delay"]

    def _tap(self, key, delay: float | None = None):
        d = delay if delay is not None else self.key_delay
        self.kbd.press(key)
        time.sleep(0.012)
        self.kbd.release(key)
        time.sleep(d)

    def _rotate_to(self, target_rotation: int):
        """Rotate from spawn (rotation 0) → target using fewest presses."""
        if target_rotation == 1:
            self._tap(self.key_rotate_cw)
        elif target_rotation == 2:
            self._tap(self.key_180)
        elif target_rotation == 3:
            self._tap(self.key_rotate_ccw)

    def execute_move(self, piece: str, move: dict):
        """
        Execute a full move.  move = { rotation, col, use_hold, score }
        col = leftmost mino column target (0-indexed).
        """
        self._reload()
        time.sleep(self.think_delay)

        # 1. Hold if needed
        if move["use_hold"]:
            self._tap(self.key_hold)
            time.sleep(0.08)

        # 2. Rotate at spawn centre (no wall-kick issues here)
        self._rotate_to(move["rotation"])

        # 3. DAS to left wall — 12 presses always reaches col 0 for any piece
        for _ in range(12):
            self._tap(self.key_left, 0.012)

        # 4. Move right exactly target_col times
        #    → leftmost mino lands at col `target_col`
        for _ in range(move["col"]):
            self._tap(self.key_right, self.move_delay)

        # 5. Hard drop
        self._tap(self.key_hard_drop)

    def press_hold(self):
        self._tap(self.key_hold)
