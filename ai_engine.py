"""
ai_engine.py — Tetris AI using heuristic evaluation (Dellacherie weights).

Supports:
  - All 7 standard tetrominoes with correct SRS shapes (4 rotations each)
  - 1-piece lookahead
  - Hold piece consideration
  - Garbage row handling (gray cells treated as filled)
"""

from __future__ import annotations
import copy
import numpy as np
from typing import Optional

# ── SRS Piece Shapes ──────────────────────────────────────────────────────────
# Each piece: list of 4 rotations, each rotation: list of (row, col) offsets
# from the piece's top-left bounding box corner.

PIECE_SHAPES: dict[str, list[list[tuple[int, int]]]] = {
    "I": [
        [(1, 0), (1, 1), (1, 2), (1, 3)],   # 0°
        [(0, 2), (1, 2), (2, 2), (3, 2)],   # 90°
        [(2, 0), (2, 1), (2, 2), (2, 3)],   # 180°
        [(0, 1), (1, 1), (2, 1), (3, 1)],   # 270°
    ],
    "J": [
        [(0, 0), (1, 0), (1, 1), (1, 2)],
        [(0, 0), (0, 1), (1, 0), (2, 0)],
        [(1, 0), (1, 1), (1, 2), (2, 2)],
        [(0, 1), (1, 1), (2, 0), (2, 1)],
    ],
    "L": [
        [(0, 2), (1, 0), (1, 1), (1, 2)],
        [(0, 0), (1, 0), (2, 0), (2, 1)],
        [(1, 0), (1, 1), (1, 2), (2, 0)],
        [(0, 0), (0, 1), (1, 1), (2, 1)],
    ],
    "O": [
        [(0, 0), (0, 1), (1, 0), (1, 1)],
        [(0, 0), (0, 1), (1, 0), (1, 1)],
        [(0, 0), (0, 1), (1, 0), (1, 1)],
        [(0, 0), (0, 1), (1, 0), (1, 1)],
    ],
    "S": [
        [(0, 1), (0, 2), (1, 0), (1, 1)],
        [(0, 0), (1, 0), (1, 1), (2, 1)],
        [(1, 1), (1, 2), (2, 0), (2, 1)],
        [(0, 1), (1, 0), (1, 1), (2, 0)],
    ],
    "T": [
        [(0, 1), (1, 0), (1, 1), (1, 2)],
        [(0, 0), (1, 0), (1, 1), (2, 0)],
        [(1, 0), (1, 1), (1, 2), (2, 1)],
        [(0, 1), (1, 0), (1, 1), (2, 1)],
    ],
    "Z": [
        [(0, 0), (0, 1), (1, 1), (1, 2)],
        [(0, 1), (1, 0), (1, 1), (2, 0)],
        [(1, 0), (1, 1), (2, 1), (2, 2)],
        [(0, 2), (1, 1), (1, 2), (2, 1)],
    ],
}

# Spawn column of the leftmost mino for each piece at rotation 0
SPAWN_COLS: dict[str, int] = {
    "I": 3, "J": 3, "L": 3, "O": 4,
    "S": 3, "T": 3, "Z": 3,
}

BOARD_ROWS = 20
BOARD_COLS = 10


# ── Board helpers ─────────────────────────────────────────────────────────────

def _piece_cells(piece: str, rotation: int, left_col: int) -> list[tuple[int, int]]:
    """Return absolute (row, col) cells for a piece placed at left_col."""
    return [(r, c + left_col) for r, c in PIECE_SHAPES[piece][rotation]]


def _can_place(board: np.ndarray, piece: str, rotation: int, left_col: int, row_offset: int) -> bool:
    """Check if piece fits at given position."""
    for r, c in _piece_cells(piece, rotation, left_col):
        nr = r + row_offset
        if nr < 0 or nr >= BOARD_ROWS or c < 0 or c >= BOARD_COLS:
            return False
        if board[nr, c]:
            return False
    return True


def drop_row(board: np.ndarray, piece: str, rotation: int, left_col: int) -> int:
    """Find the lowest row offset where the piece lands (hard drop)."""
    row = 0
    while _can_place(board, piece, rotation, left_col, row + 1):
        row += 1
    return row


def piece_width(piece: str, rotation: int) -> int:
    """Return the column span of a piece at a given rotation."""
    cols = [c for _, c in PIECE_SHAPES[piece][rotation]]
    return max(cols) + 1   # width from left edge


def simulate_placement(
    board: np.ndarray, piece: str, rotation: int, left_col: int
) -> Optional[tuple[np.ndarray, int]]:
    """
    Place piece, clear lines, return (new_board, lines_cleared).
    Returns None if placement is invalid.
    """
    row = drop_row(board, piece, rotation, left_col)
    if not _can_place(board, piece, rotation, left_col, row):
        return None

    new_board = board.copy()
    for r, c in _piece_cells(piece, rotation, left_col):
        new_board[r + row, c] = 1

    # Clear full lines
    cleared = 0
    rows_to_keep = []
    for i in range(BOARD_ROWS):
        if new_board[i].all():
            cleared += 1
        else:
            rows_to_keep.append(new_board[i].copy())

    final = np.zeros((BOARD_ROWS, BOARD_COLS), dtype=np.int8)
    offset = BOARD_ROWS - len(rows_to_keep)
    for i, row_data in enumerate(rows_to_keep):
        final[offset + i] = row_data

    return final, cleared


# ── Heuristic evaluation ──────────────────────────────────────────────────────

def _column_heights(board: np.ndarray) -> list[int]:
    heights = []
    for c in range(BOARD_COLS):
        col = board[:, c]
        filled = np.where(col)[0]
        heights.append(BOARD_ROWS - filled[0] if len(filled) else 0)
    return heights


def evaluate(board: np.ndarray, lines_cleared: int, weights: dict) -> float:
    heights = _column_heights(board)
    aggregate_height = sum(heights)

    # Holes: empty cells blocked by a block above — very bad
    holes = 0
    for c in range(BOARD_COLS):
        block_found = False
        for r in range(BOARD_ROWS):
            if board[r, c]:
                block_found = True
            elif block_found:
                holes += 1

    bumpiness = sum(abs(heights[i] - heights[i + 1]) for i in range(BOARD_COLS - 1))

    # Near-complete rows: rows with 8 or 9 cells filled are close to clearing.
    # Reward these heavily to encourage the bot to finish filling them.
    near_complete = sum(1 for row in board if 8 <= int(row.sum()) <= 9)

    # Well analysis: find every column that is lower than both neighbours.
    # ONE deep well is desirable (I-piece slot for Tetris clears).
    # Extra wells are bad — they create un-clearable holes.
    well_depths = []
    for c in range(BOARD_COLS):
        left  = heights[c - 1] if c > 0            else 999
        right = heights[c + 1] if c < BOARD_COLS-1 else 999
        depth = min(left, right) - heights[c]
        if depth > 0:
            well_depths.append(depth)
    well_depths.sort(reverse=True)

    # Slight reward for having exactly one well (I-piece landing strip).
    # Penalise any additional wells.
    well_score = 0.0
    if well_depths:
        well_score += weights["well_bonus"] * well_depths[0]          # reward deepest well
        well_score += weights["extra_well"]  * sum(well_depths[1:])   # penalise extras

    score = (
        weights["aggregate_height"] * aggregate_height
        + weights["complete_lines"]   * lines_cleared
        + weights["holes"]            * holes
        + weights["bumpiness"]        * bumpiness
        + weights["near_complete"]    * near_complete
        + well_score
    )
    return score


# ── Move finder ───────────────────────────────────────────────────────────────

def _all_placements(board: np.ndarray, piece: str) -> list[tuple[int, int, float]]:
    """Return list of (rotation, left_col, raw_board, lines) for all valid placements."""
    results = []
    for rot in range(4):
        width = piece_width(piece, rot)
        for col in range(BOARD_COLS - width + 1):
            result = simulate_placement(board, piece, rot, col)
            if result is not None:
                results.append((rot, col, result[0], result[1]))
    return results


def find_best_move(
    board: np.ndarray,
    current_piece: str,
    next_piece: Optional[str],
    hold_piece: Optional[str],
    can_hold: bool,
    weights: dict,
    lookahead: int = 1,
) -> dict:
    """
    Find the best move. Returns:
      { "rotation": int, "col": int, "use_hold": bool, "score": float }
    """
    best = {"rotation": 0, "col": 0, "use_hold": False, "score": -1e18}

    pieces_to_try = [(current_piece, False)]
    if can_hold and hold_piece and hold_piece != current_piece:
        pieces_to_try.append((hold_piece, True))
    elif can_hold and hold_piece is None and next_piece:
        pieces_to_try.append((next_piece, True))

    for piece, use_hold in pieces_to_try:
        for rot, col, new_board, lines in _all_placements(board, piece):
            if lookahead >= 1 and next_piece:
                # Evaluate with lookahead: score = max over next piece placements
                lookahead_piece = current_piece if use_hold else next_piece
                if lookahead_piece:
                    sub_scores = []
                    for r2, c2, b2, l2 in _all_placements(new_board, lookahead_piece):
                        sub_scores.append(evaluate(b2, lines + l2, weights))
                    score = max(sub_scores) if sub_scores else evaluate(new_board, lines, weights)
                else:
                    score = evaluate(new_board, lines, weights)
            else:
                score = evaluate(new_board, lines, weights)

            if score > best["score"]:
                best = {"rotation": rot, "col": col, "use_hold": use_hold, "score": score}

    return best
