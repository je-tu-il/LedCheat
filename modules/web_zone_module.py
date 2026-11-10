import hashlib
import threading
import time
from typing import Callable, Optional, Tuple
from PIL import Image, ImageChops
import numpy as np
import requests

from core.led_controller import LedController


class WebZoneModule:
    """Module 4: Web Page / Screen Zone Change Detector.
    Monitors a selected region on screen (e.g. an element of a webpage) or a web URL,
    and blinks the Caps Lock LED when a visual or content change is detected.
    """

    def __init__(self, led_ctrl: LedController, config: dict, on_update_cb: Optional[Callable] = None):
        self.led_ctrl = led_ctrl
        self.config = config
        self.on_update_cb = on_update_cb

        self._running = False
        self._thread = None
        self.baseline_image: Optional[Image.Image] = None
        self.latest_image: Optional[Image.Image] = None
        self.baseline_html_hash: Optional[str] = None
        self.last_diff_pct: float = 0.0

    def update_config(self, new_config: dict):
        self.config = new_config

    def set_zone_rect(self, rect: Tuple[int, int, int, int]):
        """Sets the bounding box [x, y, width, height] to monitor."""
        self.config.setdefault("web_zone", {})["zone_rect"] = list(rect)
        self.reset_baseline()

    def reset_baseline(self):
        """Captures a new baseline image or hash."""
        self.baseline_image = self._capture_current_zone()
        self.baseline_html_hash = self._fetch_url_hash()
        self.last_diff_pct = 0.0
        if self.on_update_cb:
            self.on_update_cb({
                "type": "baseline_reset",
                "diff_pct": 0.0,
                "baseline_img": self.baseline_image
            })

    def _capture_current_zone(self) -> Optional[Image.Image]:
        """Captures the defined zone from screen."""
        rect = self.config.get("web_zone", {}).get("zone_rect")
        if not rect or len(rect) < 4:
            return None

        x, y, w, h = rect
        if w <= 0 or h <= 0:
            return None

        # 1. Try mss
        try:
            import mss
            with mss.mss() as sct:
                bbox = {"left": int(x), "top": int(y), "width": int(w), "height": int(h)}
                shot = sct.grab(bbox)
                return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        except Exception:
            pass

        # 2. Try PIL ImageGrab
        try:
            from PIL import ImageGrab
            return ImageGrab.grab(bbox=(int(x), int(y), int(x + w), int(y + h)))
        except Exception:
            pass

        return None

    def _fetch_url_hash(self) -> Optional[str]:
        target_url = self.config.get("web_zone", {}).get("target_url", "").strip()
        if not target_url:
            return None
        try:
            resp = requests.get(target_url, timeout=4.0, headers={"User-Agent": "LedCheat/1.0"})
            if resp.status_code == 200:
                return hashlib.md5(resp.content).hexdigest()
        except Exception:
            pass
        return None

    def _calculate_image_diff_pct(self, img1: Image.Image, img2: Image.Image) -> float:
        """Calculates percentage of differing pixels between two images."""
        if img1.size != img2.size:
            img2 = img2.resize(img1.size)

        diff = ImageChops.difference(img1.convert("RGB"), img2.convert("RGB"))
        stat = np.array(diff)
        diff_pixels = np.count_nonzero(stat) / 3.0
        total_pixels = img1.width * img1.height
        if total_pixels == 0:
            return 0.0
        return float((diff_pixels / total_pixels) * 100.0)

    def start(self):
        if self._running:
            return
        self._running = True
        self.reset_baseline()
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _monitor_loop(self):
        while self._running:
            cfg = self.config.get("web_zone", {})
            interval = max(0.5, float(cfg.get("check_interval_sec", 2.0)))
            threshold = float(cfg.get("diff_threshold_pct", 2.0))
            blink_count = int(cfg.get("blink_count", 3))
            url_mode = bool(cfg.get("url_mode", False))

            time.sleep(interval)
            if not self._running:
                break

            change_detected = False
            diff_pct = 0.0

            if url_mode:
                # URL Mode
                current_hash = self._fetch_url_hash()
                if current_hash and self.baseline_html_hash:
                    if current_hash != self.baseline_html_hash:
                        change_detected = True
                        diff_pct = 100.0
                        self.baseline_html_hash = current_hash
            else:
                # Screen Zone Mode
                current_img = self._capture_current_zone()
                if current_img is not None:
                    self.latest_image = current_img
                    if self.baseline_image is not None:
                        diff_pct = self._calculate_image_diff_pct(self.baseline_image, current_img)
                        self.last_diff_pct = diff_pct
                        if diff_pct >= threshold:
                            change_detected = True
                            # Update baseline to prevent repeated alerts on the same change
                            self.baseline_image = current_img
                    else:
                        self.baseline_image = current_img

            if change_detected:
                # Alert via LED!
                blink_speed = self.config.get("led", {}).get("blink_speed_ms", 120)
                self.led_ctrl.blink_async(count=blink_count, on_ms=blink_speed, off_ms=blink_speed)

            if self.on_update_cb:
                self.on_update_cb({
                    "type": "check_tick",
                    "diff_pct": diff_pct,
                    "change_detected": change_detected,
                    "latest_img": self.latest_image,
                    "time": time.strftime("%H:%M:%S")
                })
