import io
import os
import re
import threading
import time
from typing import Callable, Optional
from PIL import Image

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except Exception:
    GENAI_AVAILABLE = False

from core.led_controller import LedController


class AiCheatModule:
    """Module 1: AI Screen Assistant / Cheat Mode.
    Silently captures screen upon hotkey press, queries Gemini Vision API,
    and blinks the keyboard LED corresponding to the correct answer choice.
    """

    def __init__(self, led_ctrl: LedController, config: dict, on_result_cb: Optional[Callable] = None):
        self.led_ctrl = led_ctrl
        self.config = config
        self.on_result_cb = on_result_cb
        self._is_processing = False
        self._hotkey_hook = None
        self._listener_thread = None
        self._running = False

    def update_config(self, new_config: dict):
        self.config = new_config
        # Restart hotkey listener if hotkey changed
        if self._running:
            self.stop()
            self.start()

    def start(self):
        """Registers global hotkey listener in background."""
        self._running = True
        hotkey = self.config.get("ai_cheat", {}).get("hotkey", "ctrl+alt+s")
        
        try:
            import keyboard
            keyboard.add_hotkey(hotkey, self._trigger_hotkey, suppress=False)
            self._hotkey_hook = hotkey
        except Exception as e:
            print(f"[AiCheatModule] Failed to bind hotkey with keyboard: {e}")

    def stop(self):
        self._running = False
        if self._hotkey_hook:
            try:
                import keyboard
                keyboard.remove_hotkey(self._hotkey_hook)
            except Exception:
                pass
            self._hotkey_hook = None

    def _trigger_hotkey(self):
        if self._is_processing:
            return  # Prevent concurrent queries while one is in progress
        threading.Thread(target=self.process_screen_query, daemon=True).start()

    def capture_screenshot(self) -> Optional[Image.Image]:
        """Silently grabs screenshot without playing sound or displaying overlays."""
        # 1. Try mss (ultra-fast)
        try:
            import mss
            with mss.mss() as sct:
                # Capture primary monitor
                monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                shot = sct.grab(monitor)
                return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        except Exception:
            pass

        # 2. Try PIL ImageGrab
        try:
            from PIL import ImageGrab
            return ImageGrab.grab(all_screens=True)
        except Exception:
            pass

        # 3. Try PyAutoGUI screenshot
        try:
            import pyautogui
            return pyautogui.screenshot()
        except Exception:
            pass

        return None

    def parse_gemini_answer(self, text: str) -> tuple[int, str]:
        """Extracts the numeric choice (1 to 5) and explanation from Gemini response."""
        # Check standard answer format
        match = re.search(r"ANSWER:\s*([0-9]+)", text, re.IGNORECASE)
        if match:
            ans = int(match.group(1))
            exp_match = re.search(r"EXPLANATION:\s*(.*)", text, re.IGNORECASE | re.DOTALL)
            exp = exp_match.group(1).strip() if exp_match else text.strip()
            return ans, exp

        # Check for letter responses (A, B, C, D, E)
        letter_match = re.search(r"(?:answer|option|choice|bonne r[eé]ponse)\s*(?:is|est|:)?\s*([A-E])\b", text, re.IGNORECASE)
        if letter_match:
            mapping = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}
            letter = letter_match.group(1).upper()
            return mapping.get(letter, 0), text.strip()

        # Check for single digit at start
        digit_match = re.search(r"\b([1-5])\b", text)
        if digit_match:
            return int(digit_match.group(1)), text.strip()

        return 0, text.strip()

    def process_screen_query(self):
        """Main workflow: capture screen, call Gemini Vision, blink LED, report back."""
        self._is_processing = True
        start_time = time.time()
        
        try:
            api_key = self.config.get("ai_cheat", {}).get("api_key") or os.getenv("GEMINI_API_KEY", "")
            if not api_key:
                print("[AiCheatModule] No Gemini API Key configured.")
                if self.on_result_cb:
                    self.on_result_cb({
                        "success": False,
                        "error": "Clé API Gemini non configurée dans les paramètres !",
                        "elapsed": 0.0
                    })
                return

            # Capture screen
            img = self.capture_screenshot()
            if img is None:
                if self.on_result_cb:
                    self.on_result_cb({
                        "success": False,
                        "error": "Impossible de capturer l'écran.",
                        "elapsed": round(time.time() - start_time, 2)
                    })
                return

            # Resize if very large for faster upload & low latency
            max_size = (1600, 1000)
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Query Gemini API
            client = genai.Client(api_key=api_key)
            model_name = self.config.get("ai_cheat", {}).get("model", "gemini-2.5-flash")
            prompt = self.config.get("ai_cheat", {}).get("prompt_template", "Answer the question in this image. Give choice number.")

            # Convert to bytes
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85)
            img_bytes = buf.getvalue()

            response = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                    prompt
                ]
            )

            raw_text = response.text or ""
            answer_num, explanation = self.parse_gemini_answer(raw_text)
            elapsed = round(time.time() - start_time, 2)

            # Blink LED corresponding to answer
            blink_speed = self.config.get("led", {}).get("blink_speed_ms", 120)
            blink_pause = self.config.get("led", {}).get("blink_pause_ms", 120)
            restore = self.config.get("led", {}).get("restore_state", True)

            if answer_num > 0:
                # Blink answer_num times
                self.led_ctrl.blink_async(count=answer_num, on_ms=blink_speed, off_ms=blink_pause, restore_state=restore)
            else:
                # Error or unidentified: 1 long blink (400ms)
                self.led_ctrl.blink_async(count=1, on_ms=400, off_ms=100, restore_state=restore)

            if self.on_result_cb:
                self.on_result_cb({
                    "success": True,
                    "answer_num": answer_num,
                    "explanation": explanation,
                    "elapsed": elapsed,
                    "thumbnail": img
                })

        except Exception as e:
            elapsed = round(time.time() - start_time, 2)
            print(f"[AiCheatModule] Error during AI analysis: {e}")
            if self.on_result_cb:
                self.on_result_cb({
                    "success": False,
                    "error": str(e),
                    "elapsed": elapsed
                })
        finally:
            self._is_processing = False
