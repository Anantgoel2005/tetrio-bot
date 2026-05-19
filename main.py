"""
main.py — TETR.IO Bot main loop.

Controls:
  F9  = Start / Stop bot
  F10 = Quit

Piece detection strategy:
  1. After hard drop, wait for the new piece to spawn (SPAWN_WAIT).
  2. Use read_current_piece_stable() — majority-votes N screen samples.
  3. The hold piece is tracked manually (not re-read each frame) to avoid
     detection lag on the hold box. The screen hold read is used only to
     initialise the held piece when the bot starts.
  4. can_hold resets to True every time a new piece spawns (game rule).
     It becomes False after we execute a hold move, and stays False until
     the next natural piece spawns.

Game-over detection:
  If the board's top 2 rows are both fully filled for > N frames, the
  game is over — bot auto-stops.
"""

from __future__ import annotations
import time
import threading
import sys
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

# ── Timing constants ──────────────────────────────────────────────────────────
# Time to wait after hard-drop before reading the next piece.
# Must cover: lock-delay + line-clear animation + spawn.
# Default TETR.IO settings: ~150-200 ms total.
SPAWN_WAIT = 0.18   # seconds

# Max time to wait for new piece to appear after spawn wait
SPAWN_TIMEOUT = 2.0   # seconds

# If top rows are STILL empty after this long, the game is probably over
GAME_OVER_TIMEOUT = 4.0   # seconds

# Number of consecutive "no detection" cycles before giving up
MAX_MISS = 15


# ── Bot loop ──────────────────────────────────────────────────────────────────

def bot_loop():
    global running

    cfg      = cfg_mod.load()
    weights  = cfg["weights"]
    lookahead = cfg.get("lookahead", 1)
    well_col  = cfg.get("well_col", 9)

    print("[bot] Started — waiting for game to be visible...")

    # Internal hold tracking (avoids re-reading hold box every frame)
    hold_piece: str | None = reader.read_hold()
    can_hold   = True
    miss_count = 0

    while running and not quit_flag:

        # ─── 1. Detect current piece ─────────────────────────────────────────
        current_piece = reader.read_current_piece_stable(samples=3, interval=0.012)

        if current_piece is None:
            miss_count += 1
            if miss_count >= MAX_MISS:
                print("[bot] WARNING: Can't detect a piece. Is TETR.IO visible?")
                miss_count = 0
            time.sleep(0.04)
            continue

        miss_count = 0

        # ─── 2. Read board + next queue ──────────────────────────────────────
        board  = reader.read_board()
        next_q = reader.read_next_queue()

        # Zero out the top 4 rows — they contain the falling piece, not settled
        # blocks. The AI only needs the settled stack.
        settled = board.copy()
        settled[:4] = 0

        next_piece = next_q[0] if next_q else None

        print(f"[bot] piece={current_piece}  hold={hold_piece}  "
              f"next={next_q[:3]}  can_hold={can_hold}")

        # ─── 3. Sanity check: if stack is dangerously high, force clear ───────
        # Re-sync hold from screen every 10 pieces to avoid drift
        if hasattr(bot_loop, "_piece_count"):
            bot_loop._piece_count += 1
        else:
            bot_loop._piece_count = 0
        if bot_loop._piece_count % 10 == 0:
            screen_hold = reader.read_hold()
            if screen_hold is not None:
                hold_piece = screen_hold

        # ─── 4. Run AI ───────────────────────────────────────────────────────
        move = ai.find_best_move(
            board         = settled,
            current_piece = current_piece,
            next_piece    = next_piece,
            hold_piece    = hold_piece,
            can_hold      = can_hold,
            weights       = weights,
            lookahead     = lookahead,
            well_col      = well_col,
        )

        print(f"  → rot={move['rotation']} col={move['col']} "
              f"hold={move['use_hold']} score={move['score']:.2f}")

        # ─── 5. Update hold tracking ─────────────────────────────────────────
        if move["use_hold"]:
            # After hold: what was current goes to hold, what was hold comes out
            prev_hold  = hold_piece
            hold_piece = current_piece   # current piece goes into hold
            # If there was already a piece in hold, it's now the active piece.
            # The bot will pick up the new current piece on the next loop.
            can_hold   = False           # can't hold again until new piece spawns
        # can_hold resets to True automatically when a new piece spawns (step 7)

        # ─── 6. Execute move ─────────────────────────────────────────────────
        controller.execute_move(current_piece, move)

        # ─── 7. Wait for lock + new piece spawn ──────────────────────────────
        time.sleep(SPAWN_WAIT)
        can_hold = True   # new piece spawned → hold is available again

        # ─── 8. Wait for piece to become visible (handles slow line-clear anim)
        deadline = time.time() + SPAWN_TIMEOUT
        appeared = False
        while time.time() < deadline and running:
            board_check = reader.read_board()
            # New piece always spawns in top ~3 rows
            if board_check[:3].any():
                appeared = True
                break
            time.sleep(0.03)

        if not appeared:
            # Nothing appeared after SPAWN_TIMEOUT — likely game over or paused
            deadline2 = time.time() + GAME_OVER_TIMEOUT
            while time.time() < deadline2 and running:
                board_check = reader.read_board()
                if board_check[:3].any():
                    appeared = True
                    break
                time.sleep(0.1)
            if not appeared:
                print("[bot] Game over or no new piece — stopping bot.")
                running = False
                return

    print("[bot] Loop ended")


# ── Hotkey listener ───────────────────────────────────────────────────────────

def on_press(key):
    global running, quit_flag

    if key == TOGGLE_KEY:
        running = not running
        if running:
            print("[hotkey] F9 — Bot STARTED")
            # Reset piece counter on each start
            if hasattr(bot_loop, "_piece_count"):
                del bot_loop._piece_count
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
    print("  F9  = Start / Pause")
    print("  F10 = Quit")
    print("=" * 55)
    print("  TIP: Run debug_view.py first to verify detection.")
    print("  Switch to TETR.IO, start a game, then press F9.")
    print()

    with pynput_kb.Listener(on_press=on_press) as listener:
        listener.join()


if __name__ == "__main__":
    main()
