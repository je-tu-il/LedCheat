import ctypes
from ctypes import wintypes
import re
import threading
import time
from typing import Callable, List, Optional, Set
import psutil

from core.led_controller import LedController

user32 = ctypes.windll.user32

class AppMonitorModule:
    """Module 2: App Notification Monitor.
    Monitors a selected desktop application (e.g., Discord, WhatsApp, Telegram, Outlook)
    and blinks the keyboard LED when a notification, badge change, or window flash occurs.
    """

    def __init__(self, led_ctrl: LedController, config: dict, on_event_cb: Optional[Callable] = None):
        self.led_ctrl = led_ctrl
        self.config = config
        self.on_event_cb = on_event_cb
        
        self._running = False
        self._monitor_thread = None
        self._last_titles: dict[int, str] = {}
        self._last_notif_time = 0.0

    @staticmethod
    def get_running_applications() -> List[str]:
        """Returns a sorted list of unique running application executables."""
        apps: Set[str] = set()
        for p in psutil.process_iter(['name']):
            try:
                name = p.info['name']
                if name and name.endswith('.exe'):
                    # Filter out system low-level background processes for cleaner UI
                    if name.lower() not in ["svchost.exe", "system", "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe"]:
                        apps.add(name)
            except Exception:
                pass
        return sorted(list(apps), key=lambda s: s.lower())

    def update_config(self, new_config: dict):
        self.config = new_config

    def start(self):
        if self._running:
            return
        self._running = True
        self._last_titles.clear()
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def stop(self):
        self._running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=1.0)
            self._monitor_thread = None

    def _get_process_windows(self, target_proc: str) -> List[tuple[int, str]]:
        """Finds all visible windows belonging to target_proc."""
        windows = []
        target_clean = target_proc.lower()

        def enum_cb(hwnd, _):
            if user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                try:
                    proc = psutil.Process(pid.value)
                    if proc.name().lower() == target_clean:
                        length = user32.GetWindowTextLengthW(hwnd)
                        if length > 0:
                            buff = ctypes.create_unicode_buffer(length + 1)
                            user32.GetWindowTextW(hwnd, buff, length + 1)
                            windows.append((hwnd, buff.value))
                except Exception:
                    pass
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        return windows

    def _has_notification_badge(self, title: str) -> bool:
        """Detects unread count patterns like '(1)', '[2]', '•', '*' in window title."""
        # e.g., "(1) Discord", "[3] Messages", "• Telegram", "* Slack"
        patterns = [
            r"\(\s*\d+\s*\)",      # (1), (2), (99+)
            r"\[\s*\d+\s*\]",      # [1], [5]
            r"^\s*[\*•●]\s*",      # leading bullet or asterisk
            r"\b(?:new message|nouv(?:eau|elle)|notification)\b"
        ]
        for pat in patterns:
            if re.search(pat, title, re.IGNORECASE):
                return True
        return False

    def _monitor_loop(self):
        while self._running:
            target_proc = self.config.get("app_monitor", {}).get("target_process", "Discord.exe")
            poll_interval = self.config.get("app_monitor", {}).get("poll_interval_ms", 800) / 1000.0
            blink_count = self.config.get("app_monitor", {}).get("blink_count", 2)
            blink_speed = self.config.get("app_monitor", {}).get("blink_speed_ms", 100)

            windows = self._get_process_windows(target_proc)
            current_time = time.time()

            for hwnd, current_title in windows:
                prev_title = self._last_titles.get(hwnd)
                
                # Check for change
                if prev_title is not None and prev_title != current_title:
                    # Title changed! Check if it's a notification
                    is_notif = self._has_notification_badge(current_title) or (not self._has_notification_badge(prev_title) and self._has_notification_badge(current_title))
                    
                    # Also trigger if user configured any title change
                    if is_notif or self.config.get("app_monitor", {}).get("detection_mode") == "title_change":
                        # Cooldown of at least 3 seconds between alerts for the same app
                        if current_time - self._last_notif_time > 3.0:
                            self._last_notif_time = current_time
                            self.led_ctrl.blink_async(count=blink_count, on_ms=blink_speed, off_ms=blink_speed)
                            
                            if self.on_event_cb:
                                self.on_event_cb({
                                    "process": target_proc,
                                    "title": current_title,
                                    "time": time.strftime("%H:%M:%S")
                                })

                self._last_titles[hwnd] = current_title

            time.sleep(poll_interval)
