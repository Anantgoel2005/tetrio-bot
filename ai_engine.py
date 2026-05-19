"""
ai_engine.py — TETR.IO Tetris AI using 9-0 stacking strategy.

Strategy:
  Keep 9 columns stacked flat. Leave column WELL_COL (default=9, right)
  open as the I-piece well. Drop vertical I-pieces into the well for
  Tetrises (4-line clears) for maximum scoring efficiency.

Algorithm:
  Beam-search over all (piece, rotation, col) placements with 1-piece
  lookahead. The evaluation function rewards:
    - Line clears (highest weight)
    - Tetris-ready rows (9/9 non-well cells filled)
    - Deep, uncontaminated I-piece well
    - Low stack height & bumpiness in non-well columns
    - Zero holes (holes make future clears impossible)
"""

from __future__ import annotations
import numpy as np
from typing import Optional

# ── SRS Piece Shapes ──────────────────────────────────────────────────────────
# (row_offset, col_offset) from the bounding-box top-left corner.
# 4 rotations per piece (0=spawn, 1=CW, 2=180, 3=CCW).

PIECE_SHAPES: dict[str, list[list[tuple[int, int]]]] = {
    "I": [
        [(1,0),(1,1),(1,2),(1,3)],   # flat
        [(0,2),(1,2),(2,2),(3,2)],   # vertical
        [(2,0),(2,1),(2,2),(2,3)],   # flat (same as 0 for placement)
        [(0,1),(1,1),(2,1),(3,1)],   # vertical (same as 1 for placement)
    ],
    "J": [
        [(0,0),(1,0),(1,1),(1,2)],
        [(0,0),(0,1),(1,0),(2,0)],
        [(1,0),(1,1),(1,2),(2,2)],
        [(0,1),(1,1),(2,0),(2,1)],
    ],
    "L": [
        [(0,2),(1,0),(1,1),(1,2)],
        [(0,0),(1,0),(2,0),(2,1)],
        [(1,0),(1,1),(1,2),(2,0)],
        [(0,0),(0,1),(1,1),(2,1)],
    ],
    "O": [
        [(0,0),(0,1),(1,0),(1,1)],
        [(0,0),(0,1),(1,0),(1,1)],
        [(0,0),(0,1),(1,0),(1,1)],
        [(0,0),(0,1),(1,0),(1,1)],
    ],
    "S": [
        [(0,1),(0,2),(1,0),(1,1)],
        [(0,0),(1,0),(1,1),(2,1)],
        [(1,1),(1,2),(2,0),(2,1)],
        [(0,1),(1,0),(1,1),(2,0)],
    ],
    "T": [
        [(0,1),(1,0),(1,1),(1,2)],
        [(0,0),(1,0),(1,1),(2,0)],
        [(1,0),(1,1),(1,2),(2,1)],
        [(0,1),(1,0),(1,1),(2,1)],
    ],
    "Z": [
        [(0,0),(0,1),(1,1),(1,2)],
        [(0,1),(1,0),(1,1),(2,0)],
        [(1,0),(1,1),(2,1),(2,2)],
        [(0,2),(1,1),(1,2),(2,1)],
    ],
}

# Spawn column for each piece (bounding-box left_col at spawn in TETR.IO)
SPAWN_COLS: dict[str, int] = {
    "I": 3, "J": 3, "L": 3, "O": 4,
    "S": 3, "T": 3, "Z": 3,
}

BOARD_ROWS = 20
BOARD_COLS = 10


# ── Board helpers ─────────────────────────────────────────────────────────────

def _piece_cells(piece: str, rotation: int, left_col: int) -> list[tuple[int,int]]:
    """Absolute (row, col) positions of each mino for the given placement."""
    return [(r, c + left_col) for r, c in PIECE_SHAPES[piece][rotation]]


def _can_place(board: np.ndarray, piece: str, rotation: int, left_col: int, row_off: int) -> bool:
    for r, c in _piece_cells(piece, rotation, left_col):
        nr = r + row_off
        if nr < 0 or nr >= BOARD_ROWS or c < 0 or c >= BOARD_COLS:
            return False
        if board[nr, c]:
            return False
    return True


def drop_row(board: np.ndarray, piece: str, rotation: int, left_col: int) -> int:
    """Gravity-drop the piece; return the final row offset."""
    row = 0
    while _can_place(board, piece, rotation, left_col, row + 1):
        row += 1
    return row


def piece_width(piece: str, rotation: int) -> int:
    return max(c for _, c in PIECE_SHAPES[piece][rotation]) + 1


def piece_height(piece: str, rotation: int) -> int:
    return max(r for r, _ in PIECE_SHAPES[piece][rotation]) + 1


def simulate_placement(
    board: np.ndarray, piece: str, rotation: int, left_col: int
) -> Optional[tuple[np.ndarray, int]]:
    """
    Drop piece, lock it, clear full rows.
    Returns (new_board, lines_cleared) or None if the placement is invalid.
    """
    row = drop_row(board, piece, rotation, left_col)
    if not _can_place(board, piece, rotation, left_col, row):
        return None

    nb = board.copy()
    for r, c in _piece_cells(piece, rotation, left_col):
        nb[r + row, c] = 1

    # Clear completed lines
    cleared = 0
    keep = []
    for i in range(BOARD_ROWS):
        if nb[i].all():
            cleared += 1
        else:
            keep.append(nb[i].copy())

    final = np.zeros((BOARD_ROWS, BOARD_COLS), dtype=np.int8)
    for i, rd in enumerate(keep):
        final[BOARD_ROWS - len(keep) + i] = rd

    return final, cleared


# ── Heuristic Evaluation ──────────────────────────────────────────────────────

def _col_heights(board: np.ndarray) -> list[int]:
    """Height of each column (number of rows from bottom that contain any block)."""
    h = []
    for c in range(BOARD_COLS):
        col = board[:, c]
        filled = np.where(col)[0]
        h.append(BOARD_ROWS - int(filled[0]) if len(filled) else 0)
    return h


def evaluate(
    board: np.ndarray,
    lines_cleared: int,
    weights: dict,
    well_col: int = 9,
    piece: str = "",
) -> float:
    """
    9-0 stacking heuristic evaluator.

    Args:
        board:         Board state AFTER placement and line clears.
        lines_cleared: Number of lines cleared by this placement.
        weights:       Weight dict from config.
        well_col:      Column kept empty for I-piece Tetrises (default 9 = rightmost).
        piece:         Piece just placed — enables I-piece Tetris bonus.
    """
    heights = _col_heights(board)

    # ── Holes: empty cells below any filled cell in the same column ───────────
    holes = 0
    for c in range(BOARD_COLS):
        found_block = False
        for r in range(BOARD_ROWS):
            if board[r, c]:
                found_block = True
            elif found_block:
                holes += 1

    # ── Non-well column metrics ───────────────────────────────────────────────
    nw_heights = [h for i, h in enumerate(heights) if i != well_col]
    aggregate_height = sum(nw_heights)
    bumpiness = sum(abs(nw_heights[i] - nw_heights[i+1]) for i in range(len(nw_heights) - 1))

    # ── Well depth: reward a clean, deep well ─────────────────────────────────
    left_neighbor  = heights[well_col - 1] if well_col > 0            else heights[well_col + 1]
    right_neighbor = heights[well_col + 1] if well_col < BOARD_COLS-1 else heights[well_col - 1]
    well_depth = float(max(0, min(left_neighbor, right_neighbor) - heights[well_col]))

    # ── Well contamination: penalise any block in the well column ────────────
    well_filled = int(board[:, well_col].sum())

    # ── Row completion scoring ────────────────────────────────────────────────
    # Count "Tetris-ready" rows (all 9 non-well cells filled = one I-drop away).
    # Also reward partial density exponentially.
    tetris_ready = 0
    row_density  = 0.0
    for row in board:
        nw_filled = int(sum(row[c] for c in range(BOARD_COLS) if c != well_col))
        if nw_filled == 9:
            tetris_ready += 1
        elif nw_filled >= 6:
            row_density += (nw_filled - 5) ** 2  # 6→1, 7→4, 8→9

    # ── I-piece Tetris bonus ──────────────────────────────────────────────────
    # Extra reward when the I piece actually clears lines.
    tetris_bonus = 0.0
    if piece == "I" and lines_cleared > 0:
        tetris_bonus = weights.get("tetris_bonus", 8.0) * lines_cleared

    # ── Maximum column height (game-over prevention) ──────────────────────────
    # Only penalise when height > 17 (3 rows from top) — at this point even
    # a single bad placement will top out the board.
    max_height = max(heights) if heights else 0
    danger_penalty = 0.0
    if max_height >= 18:
        danger_penalty = -weights.get("danger", 5.0) * (max_height - 17) ** 2

    score = (
        weights["complete_lines"]     * lines_cleared
        + tetris_bonus
        + weights["tetris_ready"]     * tetris_ready
        + weights["row_density"]      * row_density
        + weights["aggregate_height"] * aggregate_height
        + weights["holes"]            * holes
        + weights["bumpiness"]        * bumpiness
        + weights["well_depth"]       * well_depth
        + weights["well_contamination"] * well_filled
        + danger_penalty
    )
    return score


# ── Move Finder ───────────────────────────────────────────────────────────────

def _all_placements(board: np.ndarray, piece: str) -> list[tuple[int, int, np.ndarray, int]]:
    """
    Return list of (rotation, left_col, result_board, lines_cleared)
    for all valid placements of piece on board.
    Deduplicates symmetric rotations (e.g. I flat rot=0 and rot=2 are identical).
    """
    results = []
    seen: set[bytes] = set()
    for rot in range(4):
        width = piece_width(piece, rot)
        for col in range(BOARD_COLS - width + 1):
            r = simulate_placement(board, piece, rot, col)
            if r is None:
                continue
            nb, lines = r
            key = nb.tobytes()
            if key in seen:
                continue
            seen.add(key)
            results.append((rot, col, nb, lines))
    return results


def _tetris_ready_count(board: np.ndarray, well_col: int) -> int:
    """Count rows where all 9 non-well cells are filled."""
    return sum(
        1 for row in board
        if int(sum(row[c] for c in range(BOARD_COLS) if c != well_col)) == 9
    )


def find_best_move(
    board:         np.ndarray,
    current_piece: str,
    next_piece:    Optional[str],
    hold_piece:    Optional[str],
    can_hold:      bool,
    weights:       dict,
    lookahead:     int = 1,
    well_col:      int = 9,
) -> dict:
    """
    Find the best move for the current piece using beam search with 1-piece lookahead.

    Returns:
        dict with keys: rotation, col, use_hold, score

    Smart I-piece strategy:
      - If current piece is I AND there are ≥ 2 Tetris-ready rows:
        Force I into the well (rotated vertical, target col = well_col - 2).
      - If current piece is I AND there are 0 Tetris-ready rows AND can_hold:
        Hold the I piece and play the swap piece instead.
      - Otherwise: evaluate all placements normally, including hold option.
    """
    best: dict = {"rotation": 0, "col": 0, "use_hold": False, "score": -1e18}

    ready_rows = _tetris_ready_count(board, well_col)

    # ── Build candidate (piece_to_play, use_hold) list ────────────────────────
    candidates: list[tuple[str, bool]] = []

    if current_piece == "I":
        if ready_rows >= 2 and can_hold is not False:
            # Force I into well — only try vertical rotations (rot=1 and rot=3)
            # rot=1: mino at bounding-box col 2 → left_col = well_col - 2
            # (we still let the loop below try all rotations; the score will
            # naturally favour well placement because of well_depth + tetris_bonus)
            candidates.append(("I", False))
        elif ready_rows == 0 and can_hold:
            # No rows ready: hold I, play whatever is in hold/next
            swap = hold_piece if hold_piece else next_piece
            if swap and swap != current_piece:
                candidates.append((swap, True))
            # Fallback: play I anyway if no swap available
            candidates.append(("I", False))
        else:
            candidates.append(("I", False))
            if can_hold:
                swap = hold_piece if hold_piece else next_piece
                if swap and swap != current_piece:
                    candidates.append((swap, True))
    else:
        candidates.append((current_piece, False))
        if can_hold:
            swap = hold_piece if hold_piece else next_piece
            if swap and swap != current_piece:
                candidates.append((swap, True))

    # ── Evaluate all placements for each candidate ───────────────────────────
    for piece_to_play, use_hold in candidates:
        # What piece comes next in the queue after this move?
        if use_hold:
            if hold_piece:
                lookahead_piece = next_piece
            else:
                # We used next_piece as our swap, so we don't know the piece after it
                lookahead_piece = None
        else:
            lookahead_piece = next_piece

        for rot, col, nb, lines in _all_placements(board, piece_to_play):
            if lookahead >= 1 and lookahead_piece:
                # 1-piece lookahead: score = max over all placements of next piece
                sub_scores = [
                    evaluate(b2, lines + l2, weights, well_col, lookahead_piece)
                    for _, _, b2, l2 in _all_placements(nb, lookahead_piece)
                ]
                score = max(sub_scores) if sub_scores else evaluate(nb, lines, weights, well_col, piece_to_play)
            else:
                score = evaluate(nb, lines, weights, well_col, piece_to_play)

            if score > best["score"]:
                best = {
                    "rotation": rot,
                    "col":      col,
                    "use_hold": use_hold,
                    "score":    score,
                }

    return best
