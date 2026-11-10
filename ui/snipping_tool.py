import tkinter as tk
from typing import Callable, Optional, Tuple


class SnippingOverlay:
    """Transparent full-screen overlay for selecting a rectangular zone on screen."""

    def __init__(self, on_selected: Callable[[Tuple[int, int, int, int]], None]):
        self.on_selected = on_selected
        self.root = tk.Toplevel()
        
        # Configure full-screen borderless window
        self.root.attributes("-alpha", 0.35)
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.config(cursor="cross")

        self.canvas = tk.Canvas(self.root, cursor="cross", bg="grey15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.start_x = 0
        self.start_y = 0
        self.rect_id = None

        # Bindings
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.root.bind("<Escape>", lambda e: self.close())

        # Display helper hint text
        self.hint_text = self.canvas.create_text(
            self.root.winfo_screenwidth() // 2,
            60,
            text="Glissez pour sélectionner la zone à surveiller | Échap pour annuler",
            fill="white",
            font=("Segoe UI", 16, "bold")
        )

    def _on_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y,
            outline="#00ffcc", width=3, fill="#00ffcc", stipple="gray25"
        )

    def _on_drag(self, event):
        cur_x, cur_y = event.x, event.y
        self.canvas.coords(self.rect_id, self.start_x, self.start_y, cur_x, cur_y)

    def _on_release(self, event):
        end_x, end_y = event.x, event.y
        x1 = min(self.start_x, end_x)
        y1 = min(self.start_y, end_y)
        x2 = max(self.start_x, end_x)
        y2 = max(self.start_y, end_y)
        w = x2 - x1
        h = y2 - y1

        self.close()
        if w > 10 and h > 10:
            self.on_selected((x1, y1, w, h))

    def close(self):
        try:
            self.root.destroy()
        except Exception:
            pass
