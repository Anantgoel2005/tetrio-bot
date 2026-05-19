"""
main.py — TETR.IO Bot main loop.

Controls:
  F9  = Start / Stop bot
  F10 = Quit

How piece tracking works (reliable):
  - We track the NEXT QUEUE from the sidebar.
  - When next_queue[0] changes, a new piece spawned.
  - current_piece = what next_queue[0] WAS before the change.
  - For the very first piece we read it from the board pixels.
"""

from __future__ import annotations
import time
import threading
import sys
import numpy as np
from pynput import keyboard as pynput_kb
from pynput.keyboard import Key

import config as cfg_mod
import ai_engine as ai
from board_reader import BoardReader
from input_controller import InputController

running   = False
quit_flag = False
reader     = BoardReader()
controller = InputController()

TOGGLE_KEY = Key.f9
QUIT_KEY   = Key.f10


# ── Bot loop ──────────────────────────────────────────────────────────────────

def bot_loop():
    cfg      = cfg_mod.load()
    weights  = cfg["weights"]
    lookahead= cfg["lookahead"]

    print("[bot] Loop started — waiting for piece…")

    prev_next_queue: list[str] = []
    current_piece: str | None  = None
    hold_piece:    str | None  = None
    can_hold = True

    while running and not quit_flag:

        # ── Read screen ───────────────────────────────────────────────────────
        board    = reader.read_board()
        next_q   = reader.read_next_queue()
        hold_now = reader.read_hold()

        if not next_q:
            time.sleep(0.05)
            continue

        # ── Detect new piece via queue shift ──────────────────────────────────
        new_piece_spawned = False

        if not prev_next_queue:
            # First read — bootstrap by reading piece from board
            current_piece = reader.read_current_piece(board)
            prev_next_queue = list(next_q)
            hold_piece = hold_now
            if current_piece:
                new_piece_spawned = True
                print(f"[bot] First piece detected from board: {current_piece}")
            else:
                time.sleep(0.05)
                continue

        elif next_q != prev_next_queue:
            # Queue shifted → new piece spawned
            # The piece that was just consumed is prev_next_queue[0]
            current_piece = prev_next_queue[0]
            prev_next_queue = list(next_q)
            hold_piece = hold_now
            can_hold = True          # hold resets each new piece
            new_piece_spawned = True
            print(f"[bot] New piece: {current_piece}  queue={next_q}  hold={hold_piece}")

        if not new_piece_spawned:
            time.sleep(0.04)
            continue

        # ── Safety: skip if we can't identify piece ───────────────────────────
        if current_piece is None:
            print("[bot] WARNING: could not identify piece, skipping")
            time.sleep(0.08)
            continue

        # ── Remove top 4 rows from board (current piece lives there) ──────────
        settled = board.copy()
        settled[:4] = 0

        # ── Run AI ───────────────────────────────────────────────────────────
        next_piece = next_q[0] if next_q else None

        move = ai.find_best_move(
            board         = settled,
            current_piece = current_piece,
            next_piece    = next_piece,
            hold_piece    = hold_piece,
            can_hold      = can_hold,
            weights       = weights,
            lookahead     = lookahead,
        )

        print(
            f"  → rot={move['rotation']} col={move['col']} "
            f"hold={move['use_hold']} score={move['score']:.2f}"
        )

        # ── Execute move ──────────────────────────────────────────────────────
        if move["use_hold"]:
            can_hold = False
            # After hold, the piece changes — update current_piece
            if hold_piece:
                current_piece, hold_piece = hold_piece, current_piece
            else:
                # Hold was empty; next piece from queue becomes current
                hold_piece = current_piece
                current_piece = next_q[0] if next_q else current_piece

        controller.execute_move(current_piece, move)

        # ── Wait for piece to lock + new piece to spawn ───────────────────────
        # Poll until the next queue actually changes (max 3 s timeout)
        deadline = time.time() + 3.0
        while time.time() < deadline and running:
            time.sleep(0.05)
            new_q = reader.read_next_queue()
            if new_q and new_q != prev_next_queue:
                break   # new piece spawned — handle it next iteration

    print("[bot] Loop ended")


# ── Hotkey listener ───────────────────────────────────────────────────────────

def on_press(key):
    global running, quit_flag

    if key == TOGGLE_KEY:
        running = not running
        if running:
            print("[hotkey] F9 — Bot STARTED")
            threading.Thread(target=bot_loop, daemon=True).start()
        else:
            print("[hotkey] F9 — Bot PAUSED")

    elif key == QUIT_KEY:
        print("[hotkey] F10 — Quitting")
        running = False
        quit_flag = True
        return False


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    cfg = cfg_mod.load()
    if not cfg_mod.is_calibrated(cfg):
        print("=" * 55)
        print("  Config not calibrated! Run:  python calibrate.py")
        print("=" * 55)
        sys.exit(1)

    print("=" * 55)
    print("  TETR.IO Bot — Ready")
    print("  F9 = Start/Pause    F10 = Quit")
    print("=" * 55)
    print("  Open TETR.IO, start a game, then press F9.")

    with pynput_kb.Listener(on_press=on_press) as listener:
        listener.join()


if __name__ == "__main__":
    main()
