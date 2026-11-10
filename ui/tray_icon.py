import threading
from typing import Callable
from PIL import Image, ImageDraw
import pystray


def create_tray_image(width=64, height=64) -> Image.Image:
    """Generates a dynamic LED icon for the system tray."""
    img = Image.new("RGBA", (width, height), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Circle with modern cyan neon glow
    draw.ellipse([8, 8, width - 8, height - 8], fill="#1f538d", outline="#00d2ff", width=4)
    # Inner LED core
    draw.ellipse([20, 20, width - 20, height - 20], fill="#00ffff")
    return img


class SystemTrayManager:
    """Manages background system tray icon and window minimize/restore."""

    def __init__(self, on_show_window: Callable, on_exit: Callable, on_test_blink: Callable):
        self.on_show_window = on_show_window
        self.on_exit = on_exit
        self.on_test_blink = on_test_blink
        self.icon: pystray.Icon | None = None
        self._thread: threading.Thread | None = None

    def start(self):
        menu = pystray.Menu(
            pystray.MenuItem("Afficher LedCheat", self._on_show, default=True),
            pystray.MenuItem("Tester la LED (2 flashs)", self._on_test),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quitter", self._on_quit)
        )
        self.icon = pystray.Icon("LedCheat", create_tray_image(), "LedCheat Pro", menu=menu)
        self._thread = threading.Thread(target=self.icon.run, daemon=True)
        self._thread.start()

    def _on_show(self, icon, item):
        self.on_show_window()

    def _on_test(self, icon, item):
        self.on_test_blink()

    def _on_quit(self, icon, item):
        self.stop()
        self.on_exit()

    def stop(self):
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None
