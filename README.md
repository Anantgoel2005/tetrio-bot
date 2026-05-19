# TETR.IO Bot 🤖

A Python bot that plays TETR.IO using screen capture + a heuristic AI engine.  
Works in **all non-ranked modes**: Marathon, Sprint, Blitz, custom VS rooms, etc.

> ⚠️ **Do NOT use this in Tetra League (ranked).** That violates the ToS and will get you banned.

---

## How it works

```
Screen → board_reader.py (OpenCV color detection)
       → ai_engine.py    (Dellacherie heuristic, 1-piece lookahead)
       → input_controller.py (pynput keyboard events)
```

---

## Setup

### 1. Install dependencies
```bash
pip install opencv-python numpy mss pynput pywin32 Pillow
```

### 2. Calibrate (FIRST TIME ONLY)
```bash
python calibrate.py
```
- Switch to TETR.IO in your browser, start a game (so the board is visible)
- The calibration tool will take a screenshot after 3 seconds
- Click the **top-left** then **bottom-right** corners of the board
- Click corners of the **Hold** box
- Click corners of each of the **5 Next** preview boxes
- Config is saved to `config.json` automatically

**Tips for calibration:**
- Use the default TETR.IO skin (colored pieces, dark background)
- Turn off board ghost piece skin changes for best color detection
- Use a zoom level where the board is clearly visible

### 3. Run the bot
```bash
python main.py
```

| Key | Action         |
|-----|----------------|
| F9  | Start / Pause  |
| F10 | Quit           |

- Switch to TETR.IO
- Start a game
- Press **F9** to activate the bot

---

## Configuration (`config.json`)

After calibration, you can tweak these settings:

| Key | Default | Description |
|-----|---------|-------------|
| `key_delay` | `0.030` | Seconds between key presses |
| `think_delay` | `0.080` | Wait after piece spawn before acting |
| `lookahead` | `1` | AI lookahead depth (0 or 1) |
| `weights.holes` | `-0.356` | Penalty for holes (more negative = avoid more) |
| `weights.aggregate_height` | `-0.510` | Penalty for stack height |

### Making the bot faster / slower
- **Faster**: decrease `key_delay` (min ~0.015) and `think_delay` (min ~0.050)
- **Slower / more human-like**: increase both values

### Improving play quality
- Set `lookahead: 1` (default) for 1-piece lookahead
- Increase `weights.holes` penalty (e.g. `-0.8`) to strongly avoid holes

---

## Files

| File | Purpose |
|------|---------|
| `calibrate.py` | Interactive setup — click board corners |
| `config.py` | Load/save configuration |
| `board_reader.py` | Screen capture + piece color detection |
| `ai_engine.py` | Tetris AI (SRS pieces + heuristic evaluation) |
| `input_controller.py` | Keyboard automation via pynput |
| `main.py` | Main loop with F9/F10 hotkeys |
| `test_ai.py` | Quick sanity check for the AI engine |

---

## Troubleshooting

**Bot is not placing pieces correctly:**
- Re-run `calibrate.py` — the board region may be off
- Make sure the game is at the same zoom / window position as during calibration

**Pieces are identified as wrong type:**
- Use the default TETR.IO skin
- Ensure the board background is dark (default theme)

**Bot places pieces too slowly / game over:**
- Decrease `think_delay` in `config.json`
- Make sure no other windows are overlapping the board region
