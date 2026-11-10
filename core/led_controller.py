import ctypes
import queue
import threading
import time
from typing import Optional

# Virtual-Key codes
VK_CAPITAL = 0x14    # Caps Lock
VK_NUMLOCK = 0x90    # Num Lock
VK_SCROLL = 0x91     # Scroll Lock

KEY_MAP = {
    "caps_lock": VK_CAPITAL,
    "num_lock": VK_NUMLOCK,
    "scroll_lock": VK_SCROLL
}

class LedController:
    """Thread-safe controller for keyboard indicator LEDs (Caps Lock, Num Lock, Scroll Lock) on Windows."""

    def __init__(self, target_key: str = "caps_lock", method: str = "auto"):
        self.target_key = target_key
        self.method = method
        self.user32 = ctypes.windll.user32
        
        # Pynput controller instance as primary/fallback
        self._pynput_ctrl = None
        try:
            from pynput.keyboard import Controller
            self._pynput_ctrl = Controller()
        except Exception:
            pass

        # COM WScript.Shell instance as fallback
        self._wscript = None
        try:
            import comtypes.client
            self._wscript = comtypes.client.CreateObject("WScript.Shell")
        except Exception:
            pass

        # Background worker queue for asynchronous blinking
        self._queue = queue.Queue()
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def set_target_key(self, target: str):
        if target in KEY_MAP:
            self.target_key = target

    def _get_vk(self) -> int:
        return KEY_MAP.get(self.target_key, VK_CAPITAL)

    def get_state(self) -> bool:
        """Returns True if the LED is currently ON, False if OFF."""
        vk = self._get_vk()
        return bool(self.user32.GetKeyState(vk) & 1)

    def _send_toggle_native(self, vk: int):
        scan = self.user32.MapVirtualKeyW(vk, 0)
        self.user32.keybd_event(vk, scan, 0, 0)
        time.sleep(0.01)
        self.user32.keybd_event(vk, scan, 2, 0)

    def _send_toggle_pynput(self):
        if self._pynput_ctrl:
            from pynput.keyboard import Key
            key_obj = Key.caps_lock
            if self.target_key == "num_lock":
                key_obj = Key.num_lock
            elif self.target_key == "scroll_lock":
                key_obj = Key.scroll_lock
            self._pynput_ctrl.tap(key_obj)
            return True
        return False

    def _send_toggle_com(self):
        if self._wscript:
            key_str = "{CAPSLOCK}"
            if self.target_key == "num_lock":
                key_str = "{NUMLOCK}"
            elif self.target_key == "scroll_lock":
                key_str = "{SCROLLLOCK}"
            self._wscript.SendKeys(key_str)
            return True
        return False

    def toggle(self):
        """Toggles the current LED state."""
        vk = self._get_vk()
        
        if self.method == "pynput":
            if self._send_toggle_pynput():
                return
        elif self.method == "com":
            if self._send_toggle_com():
                return
        elif self.method == "win32":
            self._send_toggle_native(vk)
            return

        # "auto" mode: cascade through methods
        try:
            if self._send_toggle_pynput():
                return
        except Exception:
            pass

        try:
            self._send_toggle_native(vk)
            return
        except Exception:
            pass

        try:
            self._send_toggle_com()
        except Exception:
            pass

    def set_state(self, target_state: bool):
        """Forces the LED to a specific state (True=ON, False=OFF)."""
        current = self.get_state()
        if current != target_state:
            self.toggle()

    def blink_sync(self, count: int, on_ms: int = 120, off_ms: int = 120, restore_state: bool = True):
        """Synchronously blinks the LED `count` times, then restores original state."""
        if count <= 0:
            return

        initial_state = self.get_state()
        
        for i in range(count):
            # Turn ON (or toggle to opposite)
            self.toggle()
            time.sleep(on_ms / 1000.0)
            
            # Turn OFF (or toggle back)
            self.toggle()
            if i < count - 1:
                time.sleep(off_ms / 1000.0)

        if restore_state:
            # Ensure we are in the original state
            time.sleep(0.05)
            if self.get_state() != initial_state:
                self.toggle()

    def blink_async(self, count: int, on_ms: int = 120, off_ms: int = 120, restore_state: bool = True):
        """Enqueues an asynchronous blink sequence (non-blocking)."""
        self._queue.put(("blink", count, on_ms, off_ms, restore_state))

    def pulse_beat(self, flash_ms: int = 60):
        """Fast flash designed for music rhythm without queue accumulation."""
        # Drop pending pulses if queue already has items to maintain tight rhythm
        if self._queue.qsize() < 2:
            self._queue.put(("pulse", flash_ms))

    def stop_all(self):
        """Clears pending blink operations in the queue."""
        with self._queue.mutex:
            self._queue.queue.clear()

    def _worker_loop(self):
        while self._running:
            try:
                task = self._queue.get(timeout=0.2)
                task_type = task[0]
                if task_type == "blink":
                    _, count, on_ms, off_ms, restore = task
                    self.blink_sync(count, on_ms, off_ms, restore)
                elif task_type == "pulse":
                    _, flash_ms = task
                    init_st = self.get_state()
                    self.toggle()
                    time.sleep(flash_ms / 1000.0)
                    self.toggle()
                    if self.get_state() != init_st:
                        self.toggle()
                self._queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[LedController] Worker error: {e}")

    def close(self):
        self._running = False
        self.stop_all()
