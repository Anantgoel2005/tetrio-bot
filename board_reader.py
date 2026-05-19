"""
board_reader.py — Screen capture and game state parsing for TETR.IO.

Uses HSV hue ranges for piece color classification — far more robust than
raw BGR distance because hue is invariant to brightness/monitor differences.
"""

from __future__ import annotations
import numpy as np
import cv2
import mss
from dataclasses import dataclass
from typing import Optional
import config as cfg_mod


# ── Game State ────────────────────────────────────────────────────────────────

@dataclass
class GameState:
    board: np.ndarray           # (20,10) int8 — 1=filled, 0=empty
    current_piece: Optional[str]
    hold_piece: Optional[str]
    next_queue: list[str]
    can_hold: bool = True
    game_over: bool = False


# ── HSV-based piece classification ────────────────────────────────────────────
# OpenCV HSV: H∈[0,179], S∈[0,255], V∈[0,255]
# Hue ranges for each TETR.IO default-skin piece:

PIECE_HUE_RANGES = {
    # (h_low, h_high)  — wrap-around for red handled separately
    "I": (85,  110),   # cyan
    "J": (110, 135),   # blue
    "L": (10,  25),    # orange
    "O": (25,  38),    # yellow
    "S": (38,  85),    # green
    "T": (135, 165),   # purple
    "Z": (0,   10),    # red (also 165-179, handled below)
}

MIN_SATURATION = 80   # ignore grey/background pixels
MIN_VALUE      = 60   # ignore very dark pixels


def _hue_to_piece(h: int) -> Optional[str]:
    """Map an OpenCV hue value to a piece type, or None if background."""
    if h > 165:           # red wrap-around
        return "Z"
    for piece, (lo, hi) in PIECE_HUE_RANGES.items():
        if lo <= h < hi:
            return piece
    return None


def _classify_region(bgr_region: np.ndarray) -> Optional[str]:
    """
    Given a BGR image patch, return the dominant piece type visible,
    or None if no piece color found.
    """
    if bgr_region.size == 0:
        return None
    hsv = cv2.cvtColor(bgr_region, cv2.COLOR_BGR2HSV)
    h_chan = hsv[:, :, 0].flatten()
    s_chan = hsv[:, :, 1].flatten()
    v_chan = hsv[:, :, 2].flatten()

    votes: dict[str, int] = {}
    for h, s, v in zip(h_chan, s_chan, v_chan):
        if s < MIN_SATURATION or v < MIN_VALUE:
            continue
        piece = _hue_to_piece(int(h))
        if piece:
            votes[piece] = votes.get(piece, 0) + 1

    if not votes:
        return None
    return max(votes, key=votes.get)


# ── BoardReader ───────────────────────────────────────────────────────────────

class BoardReader:
    def __init__(self):
        self.cfg = cfg_mod.load()
        self.sct = mss.mss()

    def reload_config(self):
        self.cfg = cfg_mod.load()

    def _capture_bgr(self, region: list[int]) -> Optional[np.ndarray]:
        l, t, r, b = region
        if r <= l or b <= t:
            return None
        mon = {"left": l, "top": t, "width": r - l, "height": b - t}
        raw = self.sct.grab(mon)
        img = np.frombuffer(raw.bgra, dtype=np.uint8).reshape(raw.height, raw.width, 4)
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    # ── Board ─────────────────────────────────────────────────────────────────

    def read_board(self) -> np.ndarray:
        """Return (20,10) int8 — 1=filled (any piece or garbage), 0=empty."""
        board = np.zeros((20, 10), dtype=np.int8)
        frame = self._capture_bgr(self.cfg["board_region"])
        if frame is None:
            return board

        h, w = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        cell_h = h / 20
        cell_w = w / 10

        for row in range(20):
            for col in range(10):
                cy = int((row + 0.5) * cell_h)
                cx = int((col + 0.5) * cell_w)
                ph = max(0, cy - 4); pw = max(0, cx - 4)
                patch = hsv[ph:cy+4, pw:cx+4]
                if patch.size == 0:
                    continue
                s_mean = float(patch[:, :, 1].mean())
                v_mean = float(patch[:, :, 2].mean())
                # Filled if colourful (piece) OR bright grey (garbage row)
                is_piece   = s_mean > 70 and v_mean > 70
                is_garbage = s_mean < 40 and v_mean > 100
                if is_piece or is_garbage:
                    board[row, col] = 1

        return board

    # ── Current piece ─────────────────────────────────────────────────────────

    def read_current_piece(self, board: np.ndarray = None) -> Optional[str]:
        """
        Detect the current piece by classifying colours in the top 3 rows of
        the board region (where every piece spawns). Much simpler and more
        reliable than per-cell detection.
        """
        frame = self._capture_bgr(self.cfg["board_region"])
        if frame is None:
            return None
        h = frame.shape[0]
        # Top 3 rows occupy ~15% of board height
        top = frame[:max(1, int(h * 0.16)), :]
        return _classify_region(top)

    def read_current_piece_stable(self, samples: int = 5, interval: float = 0.03) -> Optional[str]:
        """
        Multi-sample majority-vote for current piece — use this in the main loop
        for reliable detection after a new piece spawns.
        """
        import time
        votes: dict[str, int] = {}
        for _ in range(samples):
            p = self.read_current_piece()
            if p:
                votes[p] = votes.get(p, 0) + 1
            time.sleep(interval)
        if not votes:
            return None
        best = max(votes, key=votes.get)
        # Require at least half of samples to agree
        return best if votes[best] >= (samples // 2 + 1) else None

    # ── Preview regions ───────────────────────────────────────────────────────

    def read_hold(self) -> Optional[str]:
        frame = self._capture_bgr(self.cfg["hold_region"])
        if frame is None:
            return None
        return _classify_region(frame)

    def read_next_queue(self) -> list[str]:
        pieces = []
        for region in self.cfg["next_regions"]:
            frame = self._capture_bgr(region)
            if frame is not None:
                p = _classify_region(frame)
                if p:
                    pieces.append(p)
        return pieces

    # ── Full state ────────────────────────────────────────────────────────────

    def read_state(self) -> GameState:
        board   = self.read_board()
        current = self.read_current_piece(board)
        hold    = self.read_hold()
        nxt     = self.read_next_queue()
        settled = board.copy()
        settled[:4] = 0
        return GameState(
            board        = settled,
            current_piece= current,
            hold_piece   = hold,
            next_queue   = nxt,
        )
