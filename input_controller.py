"""
input_controller.py — Fast, accurate TETR.IO keyboard control.

Move execution sequence:
  1. (Optional) Hold keypress — if AI wants to swap piece
  2. Rotate to target rotation at spawn position
  3. DAS to LEFT WALL: press Left × LEFT_TAPS rapidly
     → After this the leftmost MINO of the piece is at column 0
  4. Press Right exactly (target_col + min_mino_offset) times
     → This places the leftmost MINO at the correct column
  5. Hard drop (Space)

Key insight on column calculation:
  The AI returns `col` as the bounding-box left edge.
  After DAS to left wall, the leftmost MINO lands at col 0.
  For pieces where the bounding-box left ≠ leftmost mino col
  (e.g. I-vertical: mino at bbox col 2), we must press Right
  col + min_mino_col times, not just col times.

  Example: I-vertical (rot=1), well_col=9
    AI col = 7        (bounding box left_col)
    min_mino_col = 2  (the mino is 2 cols inside the bbox)
    right_presses = 7 + 2 = 9  → mino lands at col 9 ✓

Speed note:
  Set ARR=0, DAS=67ms in TETR.IO Config → Handling for optimal speed.
  With ARR=0, the game snaps pieces to the wall in one frame.
"""

from __future__ import annotations
import time
from ai_engine import PIECE_SHAPES
from pynput.keyboard import Controller, Key, KeyCode
import config as cfg_mod

# How many left-taps to reliably reach the left wall for any piece/rotation.
# 10 taps is safe for all piece/rotation combinations even with the widest pieces.
LEFT_TAPS = 10


def _parse_key(name: str):
    special = {
        "left":  Key.left, "right": Key.right,
        "up":    Key.up,   "down":  Key.down,
        "space": Key.space, "shift": Key.shift,
        "enter": Key.enter,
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
        self.key_180        = _parse_key(k.get("rotate_180", "a"))
        self.key_hard_drop  = _parse_key(k["hard_drop"])
        self.key_hold       = _parse_key(k["hold"])
        self.key_delay      = cfg.get("key_delay",   0.012)
        self.move_delay     = cfg.get("move_delay",  0.010)
        self.think_delay    = cfg.get("think_delay", 0.015)

    # ── Low-level key control ─────────────────────────────────────────────────

    def _tap(self, key, post_delay: float | None = None):
        """Single key press + release. Post-delay defaults to key_delay."""
        self.kbd.press(key)
        time.sleep(0.006)       # 6 ms press duration — minimum reliable
        self.kbd.release(key)
        time.sleep(post_delay if post_delay is not None else self.key_delay)

    def _tap_n(self, key, n: int, spacing: float = 0.0):
        """Press key n times rapidly with `spacing` seconds between each."""
        for _ in range(n):
            self.kbd.press(key)
            time.sleep(0.006)
            self.kbd.release(key)
            if spacing > 0:
                time.sleep(spacing)

    # ── Rotation ──────────────────────────────────────────────────────────────

    def _rotate_to(self, target_rotation: int):
        """Rotate from spawn (rotation 0) to target_rotation."""
        if target_rotation == 1:
            self._tap(self.key_rotate_cw,  0.008)
        elif target_rotation == 2:
            self._tap(self.key_180,        0.008)
        elif target_rotation == 3:
            self._tap(self.key_rotate_ccw, 0.008)
        # 0 = no rotation needed

    # ── Public interface ──────────────────────────────────────────────────────

    def execute_move(self, piece: str, move: dict):
        """
        Execute a complete move as fast as possible.

        Args:
            piece: The piece currently falling (e.g. "I", "T").
            move:  dict with keys: rotation, col, use_hold.
        """
        self._reload()
        time.sleep(self.think_delay)

        rotation = move["rotation"]
        target_col = move["col"]

        # ── Step 1: Hold ─────────────────────────────────────────────────────
        if move.get("use_hold", False):
            self._tap(self.key_hold, 0.060)
            # After hold, the piece changes. The NEW piece starts at spawn (rot=0).
            # We'll rotate/move it using the AI's rotation/col (which were computed
            # for the swapped piece, not the original current piece).

        # ── Step 2: Rotate ───────────────────────────────────────────────────
        self._rotate_to(rotation)

        # ── Step 3: DAS to left wall ─────────────────────────────────────────
        # Tap left LEFT_TAPS times rapidly. After this the leftmost mino is at col 0.
        self._tap_n(self.key_left, LEFT_TAPS, spacing=0.004)
        time.sleep(0.008)   # brief settle time

        # ── Step 4: Move right to target column ──────────────────────────────
        # After DAS-left, leftmost MINO is at col 0.
        # AI's col = bounding-box left edge. The leftmost MINO may be inside the
        # bounding box (min_mino_col > 0), so we press right more times.
        if piece in PIECE_SHAPES:
            min_mino_col = min(c for _, c in PIECE_SHAPES[piece][rotation])
        else:
            min_mino_col = 0

        right_presses = target_col + min_mino_col
        if right_presses > 0:
            self._tap_n(self.key_right, right_presses, spacing=self.move_delay)

        # ── Step 5: Hard drop ─────────────────────────────────────────────────
        self._tap(self.key_hard_drop, 0.0)

    def press_hold(self):
        """Manually press hold (used for external hold triggers)."""
        self._tap(self.key_hold)
