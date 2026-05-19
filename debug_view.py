"""
debug_view.py — Real-time visualization of what the bot sees.
Run this alongside your game to diagnose detection problems.

Usage: python debug_view.py
Press Q in the window to quit.
"""

import time
import numpy as np
import cv2
from board_reader import BoardReader

PIECE_COLORS_BGR = {
    "I": (200, 200,  40),  # cyan
    "J": (200,  80,  40),  # blue
    "L": ( 40, 130, 220),  # orange
    "O": ( 40, 220, 220),  # yellow
    "S": ( 40, 200,  60),  # green
    "T": (180,  40, 150),  # purple
    "Z": ( 40,  40, 220),  # red
    None: (40, 40, 40),
}

CELL = 28   # px per cell


def draw_board(board: np.ndarray) -> np.ndarray:
    h, w = 20 * CELL, 10 * CELL
    img = np.full((h, w, 3), 15, dtype=np.uint8)
    for r in range(20):
        for c in range(10):
            x1, y1 = c * CELL, r * CELL
            if board[r, c]:
                cv2.rectangle(img, (x1+1, y1+1), (x1+CELL-2, y1+CELL-2), (120, 120, 130), -1)
            cv2.rectangle(img, (x1, y1), (x1+CELL-1, y1+CELL-1), (40, 40, 40), 1)
    return img


def draw_sidebar(current, hold, next_q) -> np.ndarray:
    img = np.full((20 * CELL, 220, 3), 20, dtype=np.uint8)

    def label(text, y, color=(200, 200, 200)):
        cv2.putText(img, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.48, color, 1)

    def piece_box(piece, x, y, size=18):
        col = PIECE_COLORS_BGR.get(piece, (50, 50, 50))
        cv2.rectangle(img, (x, y), (x + size, y + size), col, -1)
        cv2.putText(img, str(piece or "?"), (x + 2, y + 13),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)

    label("CURRENT:", 22, (100, 255, 100))
    piece_box(current, 8, 28)
    if current:
        label(current, 28 + 8, PIECE_COLORS_BGR.get(current, (200, 200, 200)))

    label("HOLD:", 70, (200, 200, 100))
    piece_box(hold, 8, 76)

    label("NEXT:", 120, (180, 180, 255))
    for i, p in enumerate(next_q[:5]):
        piece_box(p, 8, 128 + i * 28)
        label(str(p or "?"), 128 + i * 28 + 14, PIECE_COLORS_BGR.get(p, (150, 150, 150)))

    # Legend
    label("Q = quit", 20 * CELL - 12, (80, 80, 80))
    return img


def main():
    reader = BoardReader()
    print("Debug view running. Press Q in the window to quit.")
    print("Check that piece labels match what you see in the game!")

    while True:
        board    = reader.read_board()
        current  = reader.read_current_piece(board)
        hold     = reader.read_hold()
        next_q   = reader.read_next_queue()

        board_img   = draw_board(board)
        sidebar_img = draw_sidebar(current, hold, next_q)

        # Pad sidebar to same height
        h_diff = board_img.shape[0] - sidebar_img.shape[0]
        if h_diff > 0:
            sidebar_img = np.pad(sidebar_img, ((0, h_diff), (0, 0), (0, 0)))

        combined = np.hstack([board_img, sidebar_img])
        cv2.imshow("TETR.IO Bot — Debug View", combined)

        key = cv2.waitKey(80) & 0xFF
        if key == ord('q'):
            break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
