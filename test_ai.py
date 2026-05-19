import numpy as np
from ai_engine import find_best_move, evaluate, simulate_placement
import config as cfg_mod

cfg      = cfg_mod.load()
weights  = cfg["weights"]
well_col = cfg.get("well_col", 9)

print("=== Test 1: Empty board, all pieces ===")
board = np.zeros((20, 10), dtype="int8")
for piece in ["I", "J", "L", "O", "S", "T", "Z"]:
    move = find_best_move(board, piece, "T", None, True, weights, 1, well_col)
    print(piece, "rot=%d col=%d hold=%s score=%.2f" % (move["rotation"], move["col"], move["use_hold"], move["score"]))

print("\n=== Test 2: I-piece into Tetris-ready well ===")
board2 = np.zeros((20, 10), dtype="int8")
board2[18, :9] = 1
board2[19, :9] = 1
move2 = find_best_move(board2, "I", "T", None, True, weights, 1, well_col)
print("I move: rot=%d col=%d score=%.2f" % (move2["rotation"], move2["col"], move2["score"]))
result = simulate_placement(board2, "I", move2["rotation"], move2["col"])
if result:
    lines = result[1]
    print("Lines cleared:", lines, "PASS" if lines >= 2 else "FAIL")

print("\n=== Test 3: Danger penalty check ===")
board4 = np.zeros((20, 10), dtype="int8")
board4[4:, :8] = 1  # height 16
score_high = evaluate(board4, 0, weights, well_col)
board4b = np.zeros((20, 10), dtype="int8")
board4b[8:, :8] = 1  # height 12
score_low = evaluate(board4b, 0, weights, well_col)
print("High stack: %.2f  Low stack: %.2f  Danger works: %s" % (score_high, score_low, score_low > score_high))

print("\n=== Test 4: Hold I when no Tetris-ready rows ===")
board5 = np.zeros((20, 10), dtype="int8")
board5[19, 0:5] = 1
move5 = find_best_move(board5, "I", "T", None, True, weights, 1, well_col)
print("I hold=%s (expected True when no ready rows)" % move5["use_hold"])

print("\nAll tests done.")
