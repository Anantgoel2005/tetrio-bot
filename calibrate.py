"""
calibrate.py — Interactive calibration tool for the TETR.IO bot.

Run this BEFORE main.py. It opens a fullscreen overlay over a screenshot
and lets you click the corners of the board + preview boxes.

Usage:
    python calibrate.py
"""

import tkinter as tk
from tkinter import messagebox
import mss
import mss.tools
import numpy as np
from PIL import Image, ImageTk
import config as cfg_mod

# ── Steps ─────────────────────────────────────────────────────────────────────
STEPS = [
    ("Board TOP-LEFT",      "board_tl",    "Click the TOP-LEFT corner of the 20×10 board grid"),
    ("Board BOTTOM-RIGHT",  "board_br",    "Click the BOTTOM-RIGHT corner of the 20×10 board grid"),
    ("Hold TOP-LEFT",       "hold_tl",     "Click the TOP-LEFT corner of the HOLD piece box"),
    ("Hold BOTTOM-RIGHT",   "hold_br",     "Click the BOTTOM-RIGHT corner of the HOLD piece box"),
    ("Next-1 TOP-LEFT",     "next0_tl",    "Click the TOP-LEFT of the 1st NEXT piece preview"),
    ("Next-1 BOTTOM-RIGHT", "next0_br",    "Click the BOTTOM-RIGHT of the 1st NEXT piece preview"),
    ("Next-2 TOP-LEFT",     "next1_tl",    "Click the TOP-LEFT of the 2nd NEXT piece preview"),
    ("Next-2 BOTTOM-RIGHT", "next1_br",    "Click the BOTTOM-RIGHT of the 2nd NEXT piece preview"),
    ("Next-3 TOP-LEFT",     "next2_tl",    "Click the TOP-LEFT of the 3rd NEXT piece preview"),
    ("Next-3 BOTTOM-RIGHT", "next2_br",    "Click the BOTTOM-RIGHT of the 3rd NEXT piece preview"),
    ("Next-4 TOP-LEFT",     "next3_tl",    "Click the TOP-LEFT of the 4th NEXT piece preview"),
    ("Next-4 BOTTOM-RIGHT", "next3_br",    "Click the BOTTOM-RIGHT of the 4th NEXT piece preview"),
    ("Next-5 TOP-LEFT",     "next4_tl",    "Click the TOP-LEFT of the 5th NEXT piece preview"),
    ("Next-5 BOTTOM-RIGHT", "next4_br",    "Click the BOTTOM-RIGHT of the 5th NEXT piece preview"),
]


class CalibrationApp:
    def __init__(self, root: tk.Tk, screenshot: Image.Image, monitor: dict):
        self.root = root
        self.monitor = monitor
        self.points: dict = {}
        self.step_idx = 0

        # Display screenshot as canvas background
        self.tk_img = ImageTk.PhotoImage(screenshot)
        self.canvas = tk.Canvas(root, cursor="crosshair",
                                width=screenshot.width, height=screenshot.height)
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)

        # Instruction label
        self.label_var = tk.StringVar()
        self.label = tk.Label(root, textvariable=self.label_var,
                              font=("Arial", 14, "bold"), bg="#111", fg="#0ff",
                              padx=10, pady=6)
        self.label.place(x=10, y=10)
        self._update_label()

        self.canvas.bind("<Button-1>", self._on_click)

    def _update_label(self):
        if self.step_idx < len(STEPS):
            name, key, instruction = STEPS[self.step_idx]
            self.label_var.set(f"Step {self.step_idx + 1}/{len(STEPS)}: {instruction}")
        else:
            self.label_var.set("✅  All points collected — saving config…")

    def _on_click(self, event):
        if self.step_idx >= len(STEPS):
            return
        _, key, _ = STEPS[self.step_idx]
        self.points[key] = (event.x, event.y)

        # Draw a marker
        r = 5
        color = "#0ff" if self.step_idx % 2 == 0 else "#f80"
        self.canvas.create_oval(event.x - r, event.y - r, event.x + r, event.y + r,
                                 fill=color, outline="white")
        self.canvas.create_text(event.x + 8, event.y - 8, text=key,
                                 fill="white", font=("Arial", 9))

        self.step_idx += 1
        self._update_label()

        if self.step_idx >= len(STEPS):
            self.root.after(600, self._finish)

    def _finish(self):
        cfg = cfg_mod.load()
        ox, oy = self.monitor["left"], self.monitor["top"]

        def region(tl_key, br_key):
            x1, y1 = self.points[tl_key]
            x2, y2 = self.points[br_key]
            return [x1 + ox, y1 + oy, x2 + ox, y2 + oy]

        cfg["board_region"] = region("board_tl", "board_br")
        cfg["hold_region"]  = region("hold_tl",  "hold_br")
        cfg["next_regions"] = [
            region(f"next{i}_tl", f"next{i}_br") for i in range(5)
        ]

        cfg_mod.save(cfg)
        messagebox.showinfo(
            "Calibration Complete",
            "Config saved to config.json\n\nYou can now run main.py!"
        )
        self.root.destroy()


def main():
    print("Taking screenshot — switch to your browser/game window if needed.")
    print("Starting calibration in 3 seconds…")
    import time; time.sleep(3)

    with mss.mss() as sct:
        monitor = sct.monitors[1]   # primary monitor
        raw = sct.grab(monitor)
        img_array = np.frombuffer(raw.bgra, dtype=np.uint8).reshape(raw.height, raw.width, 4)
        screenshot = Image.fromarray(img_array[:, :, [2, 1, 0, 3]], "RGBA").convert("RGB")

    root = tk.Tk()
    root.title("TETR.IO Bot Calibration")
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.configure(bg="black")

    app = CalibrationApp(root, screenshot, monitor)
    root.mainloop()


if __name__ == "__main__":
    main()
