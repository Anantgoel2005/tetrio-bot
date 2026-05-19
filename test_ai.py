import numpy as np
from ai_engine import find_best_move

board = np.zeros((20, 10), dtype='int8')
weights = {
    'aggregate_height': -0.510066,
    'complete_lines':    0.760666,
    'holes':            -0.356630,
    'bumpiness':        -0.184483,
    'well_depth':       -0.100000,
}
for piece in ['I', 'J', 'L', 'O', 'S', 'T', 'Z']:
    move = find_best_move(board, piece, 'S', None, True, weights, lookahead=1)
    rot  = move['rotation']
    col  = move['col']
    hold = move['use_hold']
    sc   = move['score']
    print(f"{piece}: rot={rot} col={col} hold={hold} score={sc:.2f}")
print("AI test passed!")
